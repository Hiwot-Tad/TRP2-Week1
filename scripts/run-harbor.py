"""Run the official matrix through Harbor. Default prepares configs; --execute runs."""
import argparse, asyncio, hashlib, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--configuration',choices=['A','B','Best','All'],default='All')
parser.add_argument('--env-file',type=Path,required=True)
parser.add_argument('--execute',action='store_true')
parser.add_argument('--smoke',action='store_true',help='Use only synthetic file-roundtrip, never benchmark results')
parser.add_argument('--parallel',type=int,choices=[1,2],default=1)
parser.add_argument('--run-tag',default=None)
parser.add_argument('--task-cache',type=Path,help='Reuse an already downloaded official five-task snapshot without refreshing registry contents')
args=parser.parse_args()
quota_policy=json.loads((ROOT/'routed'/'policy.json').read_text(encoding='utf-8-sig')).get('googleQuota')
if quota_policy and args.parallel != 1:
 parser.error('This free-tier quota policy requires serial execution; independent containers do not share limiter state')
last_google_finish=None
os.chdir(ROOT)
if not args.env_file.is_file():raise SystemExit('Credential file not found; keep it outside Git')
ids=re.findall(r'^([^\s:]+):\s+https://hub.harborframework.com/tasks/swe-rebench/',(ROOT/'HELDOUT.md').read_text(encoding='utf-8-sig'),re.M)
if len(ids)!=5 or len(set(ids))!=5:raise SystemExit('Official list must have exactly five unique IDs')
if args.execute and not args.smoke:
 for filename in ['HELDOUT.md','PREDICTIONS.md']:
  subprocess.run(['git','ls-files','--error-unmatch',filename],check=True,stdout=subprocess.DEVNULL)
  subprocess.run(['git','diff','--exit-code','HEAD','--',filename],check=True,stdout=subprocess.DEVNULL)
 uncommitted=subprocess.check_output(['git','status','--porcelain','--','routed','trp2_harbor.py','Dockerfile'],text=True)
 if uncommitted.strip():raise SystemExit('Commit the plugin and adapter before the first held-out run')
commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
run_tag=args.run_tag or datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
if not re.fullmatch(r'[A-Za-z0-9_-]+',run_tag):raise SystemExit('Invalid run tag')
configs=['Best','A','B'] if args.configuration=='All' else [args.configuration]
keys={}
for line in args.env_file.read_text(encoding='utf-8-sig').splitlines():
 name,sep,value=line.partition('=')
 if sep and name.strip().endswith('_API_KEY') and value.strip():keys[name.strip()]=value.strip().strip('\"').strip("'")
def scrub(text):
 for value in keys.values():text=text.replace(value,'[REDACTED]')
 return text
source_files=sorted((ROOT/'routed').glob('*'))+[ROOT/'trp2_harbor.py']
def source_hash():
 digest=hashlib.sha256()
 for p in source_files:
  if p.is_file():digest.update(p.relative_to(ROOT).as_posix().encode()+b'\0'+p.read_bytes())
 return digest.hexdigest()
frozen=source_hash()
config_dir=ROOT/'jobs'/'runner-configs'/run_tag;config_dir.mkdir(parents=True,exist_ok=True)
task_paths={}
package_evidence=[]
if args.execute and not args.smoke and args.task_cache:
 for task_id in ids:
  local=(args.task_cache/task_id).resolve()
  if not (local/'task.toml').is_file() or not (local/'instruction.md').is_file():
   raise SystemExit('Incomplete official task snapshot: '+task_id)
  task_paths[task_id]=str(local)
  digest=hashlib.sha256()
  for source in sorted(local.rglob('*')):
   if source.is_file():digest.update(str(source.relative_to(local)).replace('\\','/').encode()+b'\0'+source.read_bytes())
  package_evidence.append({'id':task_id,'path':str(local),'snapshot_sha256':digest.hexdigest(),'source':'previously-downloaded-official-snapshot'})
  print('Using preserved official snapshot '+task_id,flush=True)
elif args.execute and not args.smoke:
 async def prepare_tasks():
  from harbor.models.task.id import PackageTaskId
  from harbor.tasks.client import TaskClient
  client=TaskClient()
  for task_id in ids:
   result=await client.download_tasks(task_ids=[PackageTaskId(org='swe-rebench',name=task_id)],
     overwrite=False,output_dir=ROOT/'jobs'/'task-cache'/run_tag,export=True)
   task_paths[task_id]=str(result.paths[0])
   package_evidence.append({'id':task_id,'path':str(result.paths[0]),'content_hash':result.results[0].content_hash})
   print('Prepared task package '+task_id,flush=True)
 asyncio.run(prepare_tasks())
items=[]
for task in (['file-roundtrip'] if args.smoke else ids):
 for cfg in configs:
  phase_env={'TRP2_CONFIGURATION':cfg}
  for name in (['GEMINI_API_KEY'] if cfg=='A' else ['NVIDIA_API_KEY'] if cfg=='B' else ['GEMINI_API_KEY','NVIDIA_API_KEY']):
   if not keys.get(name):raise SystemExit(f'Missing {name} for configuration {cfg}')
   phase_env[name]='${'+name+'}'
  job_name=f'{run_tag}-{cfg}-{task}'
  config={'job_name':job_name,'jobs_dir':str(ROOT/'jobs'),'n_concurrent_trials':1,
   'agents':[{'import_path':'trp2_harbor:RoutedAgent','env':phase_env}],
   'tasks':[{'path':str(ROOT/'smoke'/'file-roundtrip')}] if args.smoke else ([{'path':task_paths[task]}] if task in task_paths else [{'name':'swe-rebench/'+task}]),
   'environment':{'type':'docker'}}
  path=config_dir/(cfg+'-'+task+'.json');path.write_text(json.dumps(config,indent=2)+'\n',encoding='utf-8')
  items.append((task,cfg,path,ROOT/'jobs'/job_name))
plan={'benchmark':not args.smoke,'source_commit':commit,'source_sha256':frozen,
 'predictions_sha256':hashlib.sha256((ROOT/'PREDICTIONS.md').read_bytes()).hexdigest(),
 'package_evidence':package_evidence,'pairs':[{'task':t,'configuration':c,'config':str(p),'job':str(j)} for t,c,p,j in items]}
(config_dir/'plan.json').write_text(json.dumps(plan,indent=2)+'\n',encoding='utf-8')
print(f'Prepared {len(items)} pairs; source {frozen[:12]}; run tag {run_tag}',flush=True)
if not args.execute:raise SystemExit(0)

def run(item):
 task,cfg,path,job=item
 global last_google_finish
 if quota_policy and cfg in ('A','Best') and last_google_finish is not None:
  remaining=quota_policy['windowMs']/1000-(time.monotonic()-last_google_finish)
  while remaining>0:
   print('Provider quota cooldown before '+cfg+'/'+task+': '+str(round(remaining,1))+' seconds',flush=True)
   time.sleep(min(remaining,60))
   remaining=quota_policy['windowMs']/1000-(time.monotonic()-last_google_finish)
 if source_hash()!=frozen:raise RuntimeError('Plugin changed after the run plan was frozen')
 existing=list(job.glob('*/result.json')) if job.exists() else []
 if not existing:
  cmd=[sys.executable,'-m','harbor.cli.main','run','--config',str(path),'--env-file',str(args.env_file),'--yes']
  env=os.environ.copy();env['PYTHONUTF8']='1';env['PYTHONIOENCODING']='utf-8';env['PYTHONPATH']=str(ROOT)+os.pathsep+env.get('PYTHONPATH','')
  with (config_dir/(cfg+'-'+task+'.log')).open('w',encoding='utf-8') as log:
   proc=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
   for line in proc.stdout:
    clean=scrub(line);log.write(clean);log.flush();print(f'[{cfg}/{task}] {clean}',end='',flush=True)
   return_code=proc.wait()
  existing=list(job.glob('*/result.json'))
 else:return_code=0
 if len(existing)!=1:return {'task':task,'configuration':cfg,'error':'Missing or ambiguous trial result','job':str(job),'exit_code':return_code}
 if quota_policy and cfg in ('A','Best'):last_google_finish=time.monotonic()
 result=json.loads(existing[0].read_text(encoding='utf-8-sig'))
 return {'task':task,'configuration':cfg,'trial':str(existing[0].parent),'exit_code':return_code,
  'reward':(result.get('verifier_result') or {}).get('rewards',{}).get('reward'),
  'exception':(result.get('exception_info') or {}).get('exception_type')}

# Parallelism is explicit; default 1 avoids sharing provider quotas.
results=[]
with ThreadPoolExecutor(max_workers=args.parallel) as pool:
 futures={pool.submit(run,item):item for item in items}
 for future in as_completed(futures):
  try:row=future.result()
  except Exception as error:
   t,c,_,j=futures[future];row={'task':t,'configuration':c,'job':str(j),'error':scrub(str(error))}
  results.append(row)
  (config_dir/'attempts.json').write_text(json.dumps(results,indent=2)+'\n',encoding='utf-8')
  manifest={}
  for r in results:
   if r.get('trial') and not r.get('exception') and r.get('exit_code')==0:manifest.setdefault(r['task'],{})[r['configuration']]=r['trial']
  (config_dir/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
  print(f'Completed {len(results)}/{len(items)}: {row["configuration"]}/{row["task"]}',flush=True)
if any(r.get('error') or r.get('exception') or r.get('exit_code') for r in results):raise SystemExit(1)

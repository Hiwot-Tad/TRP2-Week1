"""Export every first planned trial after a full matrix finishes. Never runs inference."""
import argparse,json,runpy,subprocess,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--run-tag',required=True)
parser.add_argument('--write',action='store_true')
args=parser.parse_args()
if not args.run_tag or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in args.run_tag):raise SystemExit('Invalid tag')
plan_path=ROOT/'jobs'/'runner-configs'/args.run_tag/'plan.json'
plan=json.loads(plan_path.read_text(encoding='utf-8-sig'))
if len(plan['pairs'])!=15:raise SystemExit('Require15plannedpairs')
manifest={};inventory=[]
for pair in plan['pairs']:
    results=list(Path(pair['job']).glob('*/result.json'))
    if len(results)!=1:raise SystemExit('Notready: '+pair['configuration']+'/'+pair['task'])
    p=results[0];r=json.loads(p.read_text(encoding='utf-8-sig'))
    if not r.get('finished_at'):raise SystemExit('Trialnotfinished')
    manifest.setdefault(pair['task'],{})[pair['configuration']]=str(p.parent.resolve())
    inventory.append({'task':pair['task'],'configuration':pair['configuration'],'result_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'reward':(r.get('verifier_result') or {}).get('rewards'),'exception':(r.get('exception_info') or {}).get('exception_type')})
source_manifest=ROOT/'jobs'/'runner-configs'/args.run_tag/'counted-manifest.json'
source_manifest.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
exporter=runpy.run_path(str(ROOT/'scripts'/'export-runs.py'))
files,report=exporter['prepare'](source_manifest,ROOT,True)
if report['status']=='invalid':raise SystemExit(json.dumps(report,indent=2))
if not args.write:print(json.dumps(report,indent=2));raise SystemExit(0)
for relative,data in files.items():
    dest=ROOT/relative;dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('xb') as f:f.write(data)
portable={task:{cfg:cfg+'/'+task for cfg in ['A','B','Best']} for task in manifest}
(ROOT/'runs'/'manifest.json').write_text(json.dumps(portable,indent=2)+'\n',encoding='utf-8')
(ROOT/'runs'/'inventory.json').write_text(json.dumps({'plan_source_sha256':plan['source_sha256'],'source_commit':plan['source_commit'],'selection':'Every first planned trial, no outcome filtering','pairs':inventory},indent=2)+'\n',encoding='utf-8')
(ROOT/'runs'/'plan.json').write_bytes(plan_path.read_bytes())
commands=[['report-evaluation.py',str(ROOT/'runs'/'manifest.json'),'--json-output',str(ROOT/'runs'/'accounting.json'),'--markdown',str(ROOT/'RESULTS.md')],['audit-usage.py','--output',str(ROOT/'runs'/'observed-usage.json')],['audit-estimates.py','--output',str(ROOT/'runs'/'estimate-audit.json')]]
for cmd in commands:
    subprocess.run([sys.executable,'-X','utf8',str(ROOT/'scripts'/cmd[0]),*cmd[1:]],cwd=ROOT,check=True)
print('Exported all15plannedtrials; reviewuncertaintylabels and scancredentials before committing.')

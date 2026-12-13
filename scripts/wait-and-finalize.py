"""Wait for all planned results, then export locally. Never runs inference or publishes."""
import argparse,json,subprocess,sys,time
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[1]
a=argparse.ArgumentParser(description=__doc__);a.add_argument('--run-tag',required=True);args=a.parse_args()
if any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in args.run_tag):raise SystemExit('Invalid tag')
folder=ROOT/'jobs'/'runner-configs'/args.run_tag
plan=json.loads((folder/'plan.json').read_text(encoding='utf-8-sig'))
last=-1
while True:
    count=0
    for pair in plan['pairs']:
        files=list(Path(pair['job']).glob('*/result.json'))
        if len(files)==1:
            try:count+=bool(json.loads(files[0].read_text(encoding='utf-8-sig')).get('finished_at'))
            except (OSError,ValueError):pass
    status={'checked_at_utc':datetime.now(timezone.utc).isoformat(),'completed':count,'expected':len(plan['pairs']),'stage':'waiting'}
    (folder/'finalization-status.json').write_text(json.dumps(status,indent=2)+'\n',encoding='utf-8')
    if count!=last:print(json.dumps(status),flush=True);last=count
    if count==15:break
    time.sleep(30)
log=folder/'finalization.log'
with log.open('w',encoding='utf-8') as output:
    result=subprocess.run([sys.executable,'-X','utf8',str(ROOT/'scripts'/'finalize-evaluation.py'),'--run-tag',args.run_tag,'--write'],cwd=ROOT,stdout=output,stderr=subprocess.STDOUT)
status.update(stage='exported-review-required' if result.returncode==0 else 'export-error',exit_code=result.returncode,log=str(log))
(folder/'finalization-status.json').write_text(json.dumps(status,indent=2)+'\n',encoding='utf-8')
print(json.dumps(status),flush=True)
raise SystemExit(result.returncode)

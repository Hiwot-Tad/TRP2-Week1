"""Read-only status of a planned matrix; does not read task instructions or model text."""
import argparse,json
from pathlib import Path
from datetime import datetime
root=Path(__file__).resolve().parents[1]
a=argparse.ArgumentParser();a.add_argument('--run-tag',required=True);args=a.parse_args()
if any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in args.run_tag):raise SystemExit('Invalid tag')
plan=json.loads((root/'jobs'/'runner-configs'/args.run_tag/'plan.json').read_text(encoding='utf-8-sig'))
finished=[];active=[];passes={c:0 for c in ['A','B','Best']}
for pair in plan['pairs']:
 job=Path(pair['job']);results=list(job.glob('*/result.json')) if job.exists() else []
 if len(results)==1:
  try:r=json.loads(results[0].read_text(encoding='utf-8-sig'))
  except (OSError,ValueError):r={}
  if r.get('finished_at'):
   reward=((r.get('verifier_result') or {}).get('rewards') or {}).get('reward')
   finished.append({'task':pair['task'],'configuration':pair['configuration'],'reward':reward,'exception':(r.get('exception_info') or {}).get('exception_type')})
   passes[pair['configuration']]+=int(r.get('reward_valid') is True and reward==1)
   continue
 if job.exists():
  phase={'task':pair['task'],'configuration':pair['configuration']}
  try:
   started=json.loads((job/'result.json').read_text(encoding='utf-8-sig'))['started_at']
   stamp=datetime.fromisoformat(started)
   phase['elapsed_seconds']=round((datetime.now(stamp.tzinfo)-stamp).total_seconds())
  except (OSError,ValueError,KeyError,TypeError):pass
  active.append(phase)
print(json.dumps({'checked_at':datetime.now().isoformat(),'completed':len(finished),'total':len(plan['pairs']),'verifier_passes':passes,'active':active,'latest_finished':finished[-1] if finished else None},ensure_ascii=True))

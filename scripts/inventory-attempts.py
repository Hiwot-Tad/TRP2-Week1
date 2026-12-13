"""Inventory every planned trial, including failures, without selecting by outcome."""
import argparse, hashlib, json
from pathlib import Path
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("plan",type=Path)
parser.add_argument("--manifest",type=Path,required=True)
parser.add_argument("--inventory",type=Path,required=True)
args=parser.parse_args()
plan=json.loads(args.plan.read_text(encoding="utf-8-sig"))
manifest={}; rows=[]; missing=[]
for pair in plan["pairs"]:
    candidates=list(Path(pair["job"]).glob("*/result.json"))
    if len(candidates)!=1:
        missing.append({"task":pair["task"],"configuration":pair["configuration"],"results":len(candidates)})
        continue
    path=candidates[0]
    raw=path.read_bytes();result=json.loads(raw)
    meta=(result.get("agent_result") or {}).get("metadata") or {}
    row={"task":pair["task"],"configuration":pair["configuration"],"trial":str(path.parent.resolve()),
        "result_sha256":hashlib.sha256(raw).hexdigest(),"reward":(result.get("verifier_result") or {}).get("rewards"),
        "execution_exception":(result.get("exception_info") or {}).get("exception_type"),
        "agent_exit_code":meta.get("exit_code"),"usage_records":meta.get("usage_records"),
        "plugin_sha256":meta.get("plugin_sha256"),"pi_version":meta.get("pi_version")}
    rows.append(row)
    manifest.setdefault(pair["task"],{})[pair["configuration"]]=str(path.parent.resolve())
report={"all_pairs_present":not missing,"expected_pairs":len(plan["pairs"]),"present_pairs":len(rows),
    "plan_sha256":hashlib.sha256(args.plan.read_bytes()).hexdigest(),"source_commit":plan["source_commit"],
    "source_sha256":plan["source_sha256"],"predictions_sha256":plan["predictions_sha256"],"pairs":rows,"missing":missing,
    "selection":"Every planned first trial, including verifier failures and execution exceptions; no outcome filtering."}
for path,data in [(args.manifest,manifest),(args.inventory,report)]:
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
print(json.dumps({k:report[k] for k in ["all_pairs_present","expected_pairs","present_pairs","missing"]},indent=2))

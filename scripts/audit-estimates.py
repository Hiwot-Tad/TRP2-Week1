"""Independently compare exported Best next-call bounds with reported SDK observations."""
import argparse,json
from pathlib import Path
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--traces",type=Path,default=Path("traces"))
parser.add_argument("--output",type=Path,required=True)
args=parser.parse_args()
rows=[];switches=[]
for path in sorted(args.traces.glob("*.jsonl")):
    previous=None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        t=json.loads(line);d=t["decision"];selected=d.get("selected");u=t.get("actualUsage")
        if not selected or t.get("dispatched") is False:continue
        current=(selected["provider"],selected["model"])
        row={"task":t["task_id"],"sequence":t["sequence"],"source":str(path),"provider":current[0],"model":current[1],
            "purpose":d.get("purpose"),"estimated_input_proxy":selected.get("input"),"estimated_reused_proxy":selected.get("reused"),
            "estimated_output_reservation":selected.get("output"),"estimated_catalog_usd":selected.get("usd"),
            "reported_sdk_usd":u.get("usd") if u and u.get("measured") is True else None,
            "reported_cost_source":u.get("costSource") if u else None,
            "reported_input_tokens":sum(u[k] for k in ["input","cacheRead","cacheWrite"]) if u and all(type(u.get(k)) is int for k in ["input","cacheRead","cacheWrite"]) else None,
            "reported_output_tokens":u.get("output") if u else None,"stop_reason":u.get("stopReason") if u else None}
        rows.append(row)
        if previous and previous!=current:
            stay=next((e for e in d.get("estimates",[]) if (e["provider"],e["model"])==previous),None)
            switches.append({**row,"previous_provider":previous[0],"previous_model":previous[1],
                "stay_catalog_usd":stay.get("usd") if stay else None,"switch_catalog_usd":selected.get("usd"),
                "rule":d.get("policyRule"),"summary_expected_cost_included":False})
        if u is not None:previous=current
report={"scope":"Best only. Estimates use byte proxy plus overhead and maximum-output reservations; SDK/catalog observations are not audited spend. Summary overhead is separately metered, not part of switch candidate.",
    "rows":rows,"switches":switches,"dispatched_records":len(rows),"physical_switches":len(switches),
    "known_sdk_comparisons":sum(r["reported_sdk_usd"] is not None for r in rows)}
args.output.parent.mkdir(parents=True,exist_ok=True)
args.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
print(json.dumps({k:report[k] for k in ["dispatched_records","physical_switches","known_sdk_comparisons"]}))

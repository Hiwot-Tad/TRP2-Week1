"""Render all 15 first-attempt outcomes, retaining failures and unknown measurements."""
import argparse,json,runpy
from pathlib import Path
root=Path(__file__).resolve().parents[1]
a=argparse.ArgumentParser(description=__doc__)
a.add_argument("manifest",type=Path)
a.add_argument("--pricing",type=Path,default=root/"pricing.json")
a.add_argument("--json-output",type=Path,required=True)
a.add_argument("--markdown",type=Path,required=True)
args=a.parse_args()
accounting=runpy.run_path(str(root/"scripts"/"summarize-results.py"))
r=accounting["summarize"](args.manifest.resolve(),args.pricing.resolve(),True)
if r["loaded_pairs"]!=15:
    raise SystemExit("Refusing final report: require all 15 explicit trials")
def n(value,digits=3):
    if value is None:return "unknown"
    return str(value) if isinstance(value,int) else f"{value:.{digits}f}"
def seconds(ms):return None if ms is None else ms/1000
lines=["# Held-out results", "", "All five official IDs were attempted under A, B and Best. Every first planned trial is retained, including verifier failures and execution errors. No failed trial was replaced by a better rerun.", "", "**Evidence status:** " + ("Strict accounting checks pass." if r["complete"] else "Outcome inventory is present, but some usage/accounting checks are incomplete. This is an explicitly incomplete measurement record, not a certified complete numeric comparison."), "", "Costs below use configured effective free-tier rates from pricing.json, not an audited invoice. Provider-reported monetary totals remain unknown where unsupported. List-price estimates are separate in the JSON report. Unknown provider usage stays unknown; it is never filled with zero.", "", "| Configuration | Passed / 5 | Total effective USD | Effective USD/pass: cached / uncached / output | Cache hit rate | Median call seconds | Model switches | Summary calls |", "|---|---:|---:|---|---:|---:|---:|---:|"]
for cfg in ["A","B","Best"]:
    x=r["configurations"][cfg]
    buckets=x["cost_per_passed_buckets_usd_computed_effective"]
    split="undefined (0 passes)" if x["passes"]==0 else " / ".join(n(v,6) for v in [buckets["cacheRead"],accounting["known_sum"]([buckets["input"],buckets["cacheWrite"]]),buckets["output"]])
    rate="unknown" if x["cache_hit_rate"] is None else f"{100*x['cache_hit_rate']:.2f}%"
    lines.append(f"| {cfg} | {n(x['passes'])}/5 | {n(x['total_cost_usd_computed_effective'],6)} | {split} | {rate} | {n(seconds(x['median_call_elapsed_ms']))} | {n(x['switchcount'])} | {n(x['handoff_summary_calls'])} |")
lines += ["", "Cost per pass includes costs of all counted tasks, including failures, and is undefined when no tasks pass. Cached input means cacheRead; uncached input includes input plus cacheWrite. Failed network calls can make complete token and cost totals unknown.", "", "Full trial walltime includes setup and verification; agent execution is shown separately. The counted matrix uses pinned runtime versions; historical recovery attempts are archived separately. Setup and verification time prevent attributing full-trial timing differences solely to routing.", "", "| Official task | Config | Verifier outcome | Agent execution | Recorded calls | Unknown-usage records | Agent seconds | Full trial seconds | Switches |", "|---|---|---:|---|---:|---:|---:|---:|---:|"]
for t in sorted(r["trials"],key=lambda x:(x["task_id"],["A","B","Best"].index(x["configuration"]))):
    outcome="unknown" if t["passed"] is None else "1" if t["passed"] else "0"
    lines.append(f"| {t['task_id']} | {t['configuration']} | {outcome} | {t['execution_status']} | {n(t.get('recorded_calls',t['calls']))} | {n(t['unknown_usage_records'])} | {n(t['agent_execution_seconds'])} | {n(t['walltime_seconds'])} | {n(t['switchcount'])} |")
by={(t["task_id"],t["configuration"]):t for t in r["trials"]}
worse=[task for task in r["official_task_ids"] if by[(task,"A")]["passed"] is True and by[(task,"Best")]["passed"] is False]
lines += ["", ("Best failed tasks that A passed: " + ", ".join(worse) + ".") if worse else "No observed task has Best failing while A passes. This does not establish equal quality: execution failures, low coverage of successful trajectories and one trial per configuration limit the comparison.", "", "Do not deploy on the strength of these runs. Best's repeated handoffs, request-limit stops and provider interruptions are retained in FAILURES.md. Unknown usage and estimator/permission limitations are disclosed in KNOWN_GAPS.md. Faster termination of a failed task is not evidence of faster successful delivery.", "", "Reproduce the table with scripts/report-evaluation.py and runs/manifest.json. The machine-readable accounting report records source hashes, token buckets, configured/list costs, per-task timing and every validation issue. Smoke/tuning tasks do not appear in this results table. Independent known-response-only figures and their limits are in [evidence/final-observations.md](evidence/final-observations.md).", ""]
for path,content in [(args.json_output,json.dumps(r,indent=2,sort_keys=True,allow_nan=False)+"\n"),(args.markdown,"\n".join(lines))]:
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(content,encoding="utf-8")
print(json.dumps({"loaded_pairs":r["loaded_pairs"],"numeric_evidence_complete":r["complete"],"issues":len(r["errors"]),"passes":{c:r["configurations"][c]["passes"] for c in ["A","B","Best"]}},indent=2))

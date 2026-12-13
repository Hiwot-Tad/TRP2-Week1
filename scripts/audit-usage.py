"""Independent observed-response accounting; excludes unknown usage without calling it zero."""
import argparse,json,statistics
from pathlib import Path
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--runs",type=Path,default=Path("runs"))
parser.add_argument("--pricing",type=Path,default=Path("pricing.json"))
parser.add_argument("--output",type=Path,required=True)
args=parser.parse_args()
prices=json.loads(args.pricing.read_text(encoding="utf-8-sig"))["models"]
report={"scope":"Known completed provider responses only, not complete-run totals when unknown responses exist. Excluding unknown responses never asserts their usage/cost was zero.","configurations":{}}
fields=["input","cacheRead","cacheWrite","output"]
for cfg in ["A","B","Best"]:
    totals=dict.fromkeys(fields,0); incomplete=0; unknown=0;known=0;elapsed=[];effective=0;listed=0;passes=0;trials=0;models={}
    for directory in sorted((args.runs/cfg).glob("*")):
        result=directory/"result.json"
        journal=directory/"agent"/"trp2-receipts.jsonl"
        if not result.exists():continue
        trials+=1
        r=json.loads(result.read_text(encoding="utf-8-sig"))
        reward=((r.get("verifier_result") or {}).get("rewards") or {}).get("reward")
        passes+=int(r.get("reward_valid") is True and reward==1)
        if not journal.exists():unknown+=1;continue
        recorded=[json.loads(line) for line in journal.read_text(encoding="utf-8-sig").splitlines()]
        if not recorded or recorded[-1].get("type")!="task_receipt": incomplete+=1
        for u in recorded:
            if u.get("type")=="usage_missing":unknown+=1
            if u.get("type")!="usage":continue
            valid=u.get("modelMatches") is True and u.get("stopReason") in ["stop","length","toolUse"] and all(type(u.get(k)) is int and u[k]>=0 for k in fields)
            if not valid:unknown+=1;continue
            known+=1
            for k in fields:totals[k]+=u[k]
            if type(u.get("elapsedMs")) in [int,float]:elapsed.append(u["elapsedMs"])
            name=u["provider"]+"/"+u["model"]
            models[name]=models.get(name,0)+1
            profile=prices[name]
            effective+=sum(u[k]*profile["effectiveUsdPerMillion"][k]/1e6 for k in fields)
            listed+=sum(u[k]*profile["listUsdPerMillion"][k]/1e6 for k in fields)
    denom=totals["input"]+totals["cacheRead"]+totals["cacheWrite"]
    report["configurations"][cfg]={"trials":trials,"verifier_passes":passes,"known_provider_responses":known,"unknown_responses_or_missing_usage":unknown,"incomplete_journals":incomplete,
        "observed_tokens":totals,"observed_cache_hit_rate":totals["cacheRead"]/denom if denom else None,
        "observed_median_call_ms":statistics.median(elapsed) if elapsed else None,
        "observed_configured_effective_usd":effective,"observed_comparison_list_usd":listed,"observed_model_mix":models,
        "billing_verified":False}
args.output.parent.mkdir(parents=True,exist_ok=True)
args.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
print(json.dumps(report,indent=2))

"""Compute Brier score from frozen forecasts and explicitly reviewed observed outcomes."""
import argparse,hashlib,json,re
from pathlib import Path
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("outcomes",type=Path)
parser.add_argument("--output",type=Path,required=True)
args=parser.parse_args()
pred=root/"PREDICTIONS.md"
forecasts={name.strip():float(value) for name,value in re.findall(r"^\| ([^|]+) \| (0\.\d+) \|",pred.read_text(encoding="utf-8-sig"),re.M)}
data=json.loads(args.outcomes.read_text(encoding="utf-8-sig"))
if len(forecasts)!=3 or set(data["outcomes"])!=set(forecasts):raise SystemExit("Require exactly the three unchanged forecast names")
rows=[]
for name,probability in forecasts.items():
    item=data["outcomes"][name]
    outcome=item["outcome"]
    if type(outcome) is not int or outcome not in [0,1] or not item.get("reason") or not item.get("evidence"):raise SystemExit("Require reviewed binary outcomes, reasons and evidence")
    sources={}
    for source in item["evidence"]:
        path=root/source
        sources[source]=hashlib.sha256(path.read_bytes()).hexdigest()
    rows.append({"incident":name,"probability":probability,"observed_outcome":outcome,"squared_error":(probability-outcome)**2,"reason":item["reason"],"evidence_sha256":sources})
report={"scope":data["scope"],"limits":data["limits"],"prediction_sha256":hashlib.sha256(pred.read_bytes()).hexdigest(),"outcomes_sha256":hashlib.sha256(args.outcomes.read_bytes()).hexdigest(),"incidents":rows,"brier_score":sum(x["squared_error"] for x in rows)/len(rows),"formula":"mean((probability - observed_outcome)^2)"}
args.output.parent.mkdir(parents=True,exist_ok=True)
args.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"brier_score":report["brier_score"],"incidents":len(rows)}))

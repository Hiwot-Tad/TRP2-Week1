"""Scan tracked files and exported evidence against external API key values; print paths only."""
import argparse, subprocess, sys
from pathlib import Path
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--env-file",type=Path,required=True)
parser.add_argument("--history",action="store_true",help="Also inspect every reachable Git blob")
args=parser.parse_args()
root=Path(__file__).resolve().parents[1]
secrets=[]
for line in args.env_file.read_text(encoding="utf-8-sig").splitlines():
    name,sep,value=line.partition("=")
    value=value.strip().strip(chr(34)).strip(chr(39))
    if sep and name.strip().endswith("_API_KEY") and len(value)>=12:
        raw=value.encode()
        secrets.append((name.strip(),raw))
        secrets.extend((name.strip()+" fragment",raw[i:i+12]) for i in range(0,len(raw)-11,6))
if not secrets:
    raise SystemExit("No external key values available for audit")
tracked=subprocess.check_output(["git","ls-files","-z"],cwd=root).split(b"\0")
paths={root / p.decode("utf-8") for p in tracked if p}
for folder in ["runs","traces","evidence","evaluations"]:
    paths.update(p for p in (root/folder).rglob("*") if p.is_file())
findings=[]
for path in sorted(paths):
    if not path.is_file(): continue
    content=path.read_bytes()
    for name,value in secrets:
        if value in content:
            findings.append((str(path.relative_to(root)),name))
            break
for path,name in findings:
    print("Possible credential match:",path,"["+name+"]")
history_count=0
if args.history:
    objects=subprocess.check_output(["git","rev-list","--objects","--all"],cwd=root).splitlines()
    for item in objects:
        sha,sep,label=item.partition(b" ")
        if not sep: continue
        kind=subprocess.check_output(["git","cat-file","-t",sha.decode()],cwd=root).strip()
        if kind!=b"blob":continue
        history_count+=1
        content=subprocess.check_output(["git","cat-file","blob",sha.decode()],cwd=root)
        for name,value in secrets:
            if value in content:
                findings.append(("history "+sha.decode()+" "+label.decode("utf-8","replace"),name))
                print("Possible credential match in history:",sha.decode(),label.decode("utf-8","replace"),"["+name+"]")
                break
print("Scanned",len(paths),"files and",history_count,"historical blobs; matches:",len(findings))
sys.exit(bool(findings))

"""Package the pinned runtime from the local Docker image; never mounts host files."""
import argparse, hashlib, json, subprocess, tarfile, uuid
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--image", default="trp2-routed:0.1.0")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
out = root / "jobs" / "runtime"
out.mkdir(parents=True, exist_ok=True)
archive = out / "pi-runtime.tar.gz"
name = "trp2-runtime-" + uuid.uuid4().hex[:12]
def run(*cmd):
    return subprocess.check_output(list(cmd), text=True, encoding="utf-8").strip()
image = run("docker", "image", "inspect", args.image, "--format", "{{.Id}}")
try:
    run("docker", "run", "--name", name, "--network", "none", "--user", "root", "--entrypoint", "sh", image,
        "-c", "test $(node --version) = v24.24.0 && test $(pi --version) = 1.10.0 && tar -czf /tmp/pi-runtime.tar.gz -C / opt/pi usr/local/bin/node usr/local/bin/pi")
    run("docker", "cp", name + ":/tmp/pi-runtime.tar.gz", str(archive))
finally:
    subprocess.run(["docker", "rm", name], check=False, stdout=subprocess.DEVNULL)
with tarfile.open(archive) as bundle:
    members = bundle.getmembers()
    for member in members:
        p = Path(member.name)
        if p.is_absolute() or ".." in p.parts or not (member.name == "opt/pi" or member.name.startswith("opt/pi/") or member.name in {"usr/local/bin/node", "usr/local/bin/pi"}):
            raise SystemExit("Unexpected archive member")
manifest = {"archive": archive.name, "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
    "bytes": archive.stat().st_size, "entries": len(members), "source_image": image,
    "pi_version": "1.10.0", "node_version": "v24.24.0", "contains_plugin": False, "contains_credentials": False}
(out / "runtime-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
print(json.dumps(manifest, indent=2))

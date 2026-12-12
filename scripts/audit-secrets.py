"""Check candidate Git files against local credentials without printing values."""
import argparse
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--keys-file', type=Path, required=True)
parser.add_argument('--include-ignored', type=Path, action='append', default=[])
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
keys = {}
for line in args.keys_file.read_text(encoding='utf-8-sig').splitlines():
    name, sep, value = line.partition('=')
    if sep and name.strip() in {'OPENROUTER_API_KEY', 'GEMINI_API_KEY', 'NVIDIA_API_KEY'}:
        value = value.strip().strip('\"').strip("'")
        if len(value) >= 16:
            keys[name.strip()] = value.encode()
if not keys:
    raise SystemExit('No supported credentials found to check')
raw = subprocess.check_output(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=root)
paths = {root / name.decode('utf-8') for name in raw.split(b'\0') if name}
for supplied in args.include_ignored:
    resolved = (root / supplied).resolve()
    if not resolved.is_relative_to(root):
        raise SystemExit('Additional scan targets must be inside the repository')
    paths.update(p for p in resolved.rglob('*') if p.is_file())
findings = []
for path in sorted(paths):
    if not path.is_file() or path.is_symlink():
        continue
    data = path.read_bytes()
    for name, value in keys.items():
        if value in data or value[:16] in data or value[-16:] in data:
            findings.append((str(path.relative_to(root)), name))
for path, name in findings:
    print(f'Credential match: {path} ({name}); value suppressed')
if findings:
    raise SystemExit(1)
print(f'No matches for {len(keys)} saved credentials or their 16-byte ends in {len(paths)} candidate files.')

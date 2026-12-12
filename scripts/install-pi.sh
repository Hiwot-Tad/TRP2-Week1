#!/bin/bash
# Root-only installer inside a disposable Linux task container.
set -euo pipefail
work=$(mktemp -d /tmp/trp2-install.XXXXXX)
trap 'rm -rf "$work"' EXIT
node_version=24.24.0
case "$(uname -m)" in
  x86_64) arch=x64; checksum=dde10a3a9dc4b3a942ecd0aef322dd9ed3ad869eebe7988cfba8101efd6ea937 ;;
  aarch64) arch=arm64; checksum=b6f6681e3560e4d61ffbcd6686e25640624276f4b6b28015647bbeee0fb9a5a8 ;;
  *) echo 'Unsupported Node architecture' >&2; exit 1 ;;
esac
curl --fail --location --retry 3 --output "$work/node.tar.gz" "https://nodejs.org/dist/v$node_version/node-v$node_version-linux-$arch.tar.gz"
printf '%s  %s\n' "$checksum" "$work/node.tar.gz" | sha256sum --check -
mkdir -p /opt/trp2-node /opt/pi
tar -xzf "$work/node.tar.gz" -C /opt/trp2-node --strip-components=1
ln -sf /opt/trp2-node/bin/node /usr/local/bin/node
export PATH=/opt/trp2-node/bin:$PATH
base=https://github.com/earendil-works/pi/releases/download/v1.10.0
curl --fail --location --retry 3 --output /opt/pi/package.json "$base/pi-coding-agent-install-package.json"
curl --fail --location --retry 3 --output /opt/pi/package-lock.json "$base/pi-coding-agent-install-package-lock.json"
printf '%s\n' 'a0096b702ef6f9a6819a015860ad40e6dab24c100bd94a0f7b0f5a3f26bc5897  /opt/pi/package.json' '2f250ebb39c2aeaff2e9bca4f448ef20b9f12bb15e823d62b73b327661584e2e  /opt/pi/package-lock.json' | sha256sum --check -
cd /opt/pi
npm ci --omit=dev --ignore-scripts
node -e "if(require('./node_modules/@earendil-works/pi-coding-agent/package.json').version!=='1.10.0')process.exit(1)"
ln -sf /opt/pi/node_modules/.bin/pi /usr/local/bin/pi
chmod -R a+rX /opt/pi /opt/trp2-node
pi --version

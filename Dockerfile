# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim
WORKDIR /opt/pi
ADD --checksum=sha256:a0096b702ef6f9a6819a015860ad40e6dab24c100bd94a0f7b0f5a3f26bc5897 https://github.com/earendil-works/pi/releases/download/v1.10.0/pi-coding-agent-install-package.json package.json
ADD --checksum=sha256:2f250ebb39c2aeaff2e9bca4f448ef20b9f12bb15e823d62b73b327661584e2e https://github.com/earendil-works/pi/releases/download/v1.10.0/pi-coding-agent-install-package-lock.json package-lock.json
RUN npm ci --omit=dev --ignore-scripts \
    && node -e "if(require('./node_modules/@earendil-works/pi-coding-agent/package.json').version !== '1.10.0') process.exit(1)" \
    && ln -s /opt/pi/node_modules/.bin/pi /usr/local/bin/pi \
    && mkdir /workspace && chown node:node /workspace
COPY routed/ /opt/trp2/routed/
ENV HOME=/home/node
USER node
WORKDIR /workspace
ENTRYPOINT ["node", "/opt/trp2/routed/launch.mjs"]
CMD ["interactive"]

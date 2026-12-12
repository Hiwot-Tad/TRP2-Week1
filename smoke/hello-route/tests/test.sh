#!/bin/bash
set -eu
mkdir -p /logs/verifier
if node -e "const fs=require('fs');const value=fs.readFileSync('/workspace/greeting.txt','utf8');console.log(JSON.stringify({observed:value,bytes:Buffer.from(value).toString('hex')}));if(value!=='hello'+String.fromCharCode(10))process.exit(1)"; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi

# Live model verification

Verification used authorized Docker commands on 12 December 2026 with Pi 1.10.0.
The parent execution environment had Docker access. Earlier child-environment
pipe denials are historical and do not invalidate these successful executions.

## Candidate pair

- Economy via OpenRouter: nvidia/nemotron-3.5-lightning:free.
- Review via Google AI Studio: gemini-3.8-flash.
- gemini-3.7-flash is catalogued, but documentation identifies a redirect to 3.8.
  Reference: https://aistudio.google.com/docs/models/gemini-3.7-flash

The live OpenRouter catalog matches the canonical slug of the free route and
nvidia/nemotron-3.5-lightning. The paid equivalent lists USD 0.05 input and 0.16
output per million tokens. Google's published standard promotional rates are
USD 0.75 input and 3.75 output per million. This yields ratios 15 and 23.4375.
These are list-price comparisons. Actual OpenRouter probes reported cost 0;
Google billing is based on the user-declared free-tier account and has not been
independently verified from a billing dashboard.
Sources: https://openrouter.ai/api/v1/models and
https://ai.google.dev/gemini-api/docs/pricing

## Observed behavior

The latest model-check.json records successful Nemotron API and Pi SDK
tool-result round trips. Nemotron reports reasoning tokens and raw cached-token
fields, whose observed values were zero. The catalog advertises reasoning but
omits an enumerated effort list. Raw requests accepting low/high effort in an
additional smoke probe do not establish distinct effective reasoning budgets.

gemini-confirmation.json records successful Google API tool and result responses
at high effort. The first response reported 50 prompt, 12 output and 100 thinking
tokens; the second reported 135 prompt, 11 output and 12 thinking tokens.
The cached-content token field was absent. These short probes establish neither
a cache hit nor cache behavior after an effort switch. Earlier Google probes
included a timeout, an invalid request and HTTP 503; the successful bounded
retry is recorded separately.

Both models passed Pi SDK tool-call and tool-result checks. The Google low-effort
round trip is recorded in gemini-pi-roundtrip.json. The earlier Google timeout
and error probes remain available. Their zero usage is not a successful run.
The policy now uses the two verified model IDs. plugin-smoke.jsonl records one
successful routed Nemotron response from the actual extension. Harbor workflow
compatibility is being checked separately on the synthetic hello-route task.
No held-out task has been run. Provider cache hits and the effect of changing
effort are not established by these short probes.

## Evidence and reproducibility

scripts/model-check.mjs performs bounded checks in Docker; it uses no held-out
tasks. Pass the normalized env file outside the repository at
C:/Users/Hp/.config/trp2/runtime.env via docker --env-file.
The original key-file template had stray characters on a comment line. A local
normalized file was built using only the recognized key assignments. Values
were never printed. The runtime file remains outside Git.

model-check.json, gemini-confirmation.json and gemini-sdk-check.json contain
sanitized provider metadata and observations. No secrets or raw model thoughts
are intentionally persisted. local-model-check.json describes an earlier
restricted child execution and is historical only.

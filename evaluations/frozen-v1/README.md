# Preserved first evaluation

This is the unchanged first complete 15-pair evaluation of policy 1.4.1. Router/prediction source was frozen at 3ae991b; recovery transport used adapter 0.1.2 after infrastructure-only fixes. Pinned versions: Pi 1.10.0, Harbor 0.28.0. The earlier B ytmusicapi run used adapter 0.1.1 and the network installer.

Verifier passes: A 0/5, B 1/5, Best 0/5. B passed fusesoc tests despite an execution timeout. Both long B timeouts have recovered, incomplete numeric journal prefixes with explicit provenance. Google 503s leave some usage unknown. Four Best runs failed at the native 2,048-token summary cap; the remaining Best run attempted Google and received a 503.

These outcomes are retained, not replaced by a later repair. All original local jobs remain under jobs/. This submitted snapshot includes sanitized results, receipts, verifier logs, export hashes and Best decision traces. It does not certify complete numeric usage or billing.

Reproduce from the repository root:

```powershell
python scripts/report-evaluation.py evaluations/frozen-v1/runs/manifest.json --json-output jobs/recomputed-v1.json --markdown jobs/recomputed-v1.md
python scripts/audit-usage.py --runs evaluations/frozen-v1/runs --output jobs/recomputed-v1-observed.json
```

Any later summary repair and evaluation must identify its new source/policy version and preserve this history. No held-out solution or test code was used to tune the repair; the generic failure was identified from the summary stop reason and the pinned Pi helper contract.

# Claims and evidence

Current policy1.7.2 is a disclosed engineering revision after the first evaluation. Confidence below applies only to each narrow statement; it is not a calibrated probability.

| Claim | Confidence and limit | Evidence |
|---|---|---|
| Two deterministic engines advise a separate versioned policy; inadmissible advice cannot lower a work floor. | High for implementation and synthetic checks; not a formal security proof. | routed/core.mjs, routed/policy.json, tests/router.test.mjs |
| Configured review summaries retain sensitive and shell-work floors; only work clears the transient shell requirement. | High for tested behavior. | tests/summary-policy.test.mjs, routed/task.mjs |
| Current-pool native summary and subsequent work completed a simple synthetic task. | High for that one smoke, not benchmark quality. | evidence/current-pool-smoke.json and .jsonl: four calls, one switch, one reset, answer 42 |
| Pi native work retry can retain one ledger and separately record failed and successful attempts. | High for offline actual SDK lifecycle; live reliability remains measured in runs. | evidence/retry-ledger-probe.json and .jsonl, scripts/retry-ledger-probe.mjs |
| Client pacing limits process-local Google calls; final runs use serial scheduling. | High for synthetic algorithm tests, bounded for account-wide quotas. | routed/rate-limit.mjs, tests/rate-limit.test.mjs, scripts/run-harbor.py |
| Summary switches price both same-context alternatives before provider dispatch. | High for implementation; estimates are conservative bounds, not calibrated cost forecasts. | routed/task.mjs, tests/summary-policy.test.mjs; runs/estimate-audit.json supplies the final observations |
| Flash-Lite supports the tested same-model SDK tool roundtrip. | High for two calls only; quota and scale depend on account. | evidence/google-flash-lite-roundtrip.json |
| The first full evaluation had verifier passes A0/5,B1/5,Best0/5. | High for preserved results, limited by API failures and two incomplete timeout journals. | evaluations/frozen-v1/runs/manifest.json and RESULTS.md |
| Historical evidence bytes can be checked against the archived source and recorded hashes. | High for the preserved files, not a general reproducibility audit. | evaluations/frozen-v1/source/source-provenance.json; .gitattributes |
| Effective free-tier costs are calculated assumptions, separate from catalog/list and provider totals. | High for provenance distinction; billing not independently audited. | pricing.json, scripts/summarize-results.py, tests/test_results.py |

The 46 router/quota tests and 63 Python tests passed; the additional accounting checks do not change the evaluated plugin. Final verifier passes are A 2/5, B 1/5 and Best 0/5; no benchmark savings, pass-rate advantage or deployment-readiness claim is made. The counterfactual pinned-A receipt is an estimate on routed work, not an executed baseline. Missing usage can make it null. Root RESULTS.md identifies the final observations and limitations.

The source is original project work using credited Pi/Harbor APIs, not copied reference results. Predictions remain unchanged from their pre-held-out commit; no earlier Wednesday timestamp is asserted. Every failure and known limit must remain visible in FAILURES.md and KNOWN_GAPS.md.

Current regression artifacts record 46 offline Linux Node tests and 63 Python tests. The extra two accounting cases preserve measured policy stops and keep unsettled attempts unknown; they do not change evaluated routing behavior. Engine catalog-price ranking is not a claim of optimizing actual free-account spend.

The complete final outcome inventory is runs/inventory.json. Independent response accounting is runs/observed-usage.json; strict whole-run accounting remains incomplete. Observational forecast scoring is evidence/brier-score.json with its limitations and evidence hashes.

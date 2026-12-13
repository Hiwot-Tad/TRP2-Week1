# Held-out results

All five official IDs were attempted under A, B and Best. Every first planned trial is retained, including verifier failures and execution errors. No failed trial was replaced by a better rerun.

**Evidence status:** Outcome inventory is present, but some usage/accounting checks are incomplete. This is an explicitly incomplete measurement record, not a certified complete numeric comparison.

Costs below use configured effective free-tier rates from pricing.json, not an audited invoice. Provider-reported monetary totals remain unknown where unsupported. List-price estimates are separate in the JSON report. Unknown provider usage stays unknown; it is never filled with zero.

| Configuration | Passed / 5 | Total effective USD | Effective USD/pass: cached / uncached / output | Cache hit rate | Median call seconds | Model switches | Summary calls |
|---|---:|---:|---|---:|---:|---:|---:|
| A | 0/5 | unknown | undefined (0 passes) | unknown | 35.953 | 0.000 | 0.000 |
| B | 1/5 | unknown | unknown / unknown / unknown | unknown | unknown | unknown | 0.000 |
| Best | 0/5 | unknown | undefined (0 passes) | unknown | 6.204 | 1.000 | 5.000 |

Cost per pass includes costs of all counted tasks, including failures, and is undefined when no tasks pass. Cached input means cacheRead; uncached input includes input plus cacheWrite. Failed network calls can make complete token and cost totals unknown.

Full trial walltime includes setup and verification; agent execution is shown separately. The earlier B ytmusicapi trial used network installation; later trials used the same pinned runtime uploaded locally. Setup differences prevent attributing full-trial timing differences to routing.

| Official task | Config | Verifier outcome | Agent execution | Recorded calls | Unknown-usage records | Agent seconds | Full trial seconds | Switches |
|---|---|---:|---|---:|---:|---:|---:|---:|
| copier-org__copier-2646 | A | 0 | failed | 6 | 1 | 283.283 | 417.176 | 0.000 |
| copier-org__copier-2646 | B | 0 | failed | 53 | 0 | 1805.076 | 1978.351 | unknown |
| copier-org__copier-2646 | Best | 0 | failed | 2 | 0 | 24.979 | 270.508 | 0.000 |
| nesquena__hermes-webui-330_interface | A | 0 | failed | 4 | 1 | 109.481 | 412.910 | 0.000 |
| nesquena__hermes-webui-330_interface | B | 0 | succeeded | 32 | 0 | 734.127 | 844.022 | 0.000 |
| nesquena__hermes-webui-330_interface | Best | 0 | failed | 2 | 0 | 31.432 | 328.137 | 0.000 |
| olofk__fusesoc-776_interface | A | 0 | failed | 3 | 1 | 74.450 | 202.970 | 0.000 |
| olofk__fusesoc-776_interface | B | 1 | failed | 37 | 0 | 1805.077 | 1923.561 | unknown |
| olofk__fusesoc-776_interface | Best | 0 | failed | 2 | 0 | 33.164 | 242.625 | 0.000 |
| pyinfra-dev__pyinfra-1679_interface | A | 0 | failed | 8 | 1 | 259.653 | 382.928 | 0.000 |
| pyinfra-dev__pyinfra-1679_interface | B | 0 | succeeded | 41 | 0 | 607.991 | 707.755 | 0.000 |
| pyinfra-dev__pyinfra-1679_interface | Best | 0 | failed | 4 | 1 | 38.889 | 663.804 | 1.000 |
| sigma67__ytmusicapi-909_interface | A | 0 | failed | 1 | 1 | 6.147 | 125.686 | 0.000 |
| sigma67__ytmusicapi-909_interface | B | 0 | succeeded | 71 | 0 | 462.622 | 870.024 | 0.000 |
| sigma67__ytmusicapi-909_interface | Best | 0 | failed | 2 | 0 | 27.377 | 139.976 | 0.000 |

No observed task has Best failing while A passes. This does not establish equal quality: execution failures, low coverage of successful trajectories and one trial per configuration limit the comparison.

Do not deploy on the strength of these runs. Best's summary-cap failures and provider interruptions are retained in FAILURES.md. Unknown usage and estimator/permission limitations are disclosed in KNOWN_GAPS.md. Faster termination of a failed task is not evidence of faster successful delivery.

Reproduce the table with scripts/report-evaluation.py and runs/manifest.json. The machine-readable accounting report records source hashes, token buckets, configured/list costs, per-task timing and every validation issue. Smoke/tuning tasks do not appear in this results table.

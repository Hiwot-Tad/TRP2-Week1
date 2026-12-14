# Held-out results

All five official IDs were attempted under A, B and Best. Every first planned trial is retained, including verifier failures and execution errors. No failed trial was replaced by a better rerun.

**Evidence status:** Outcome inventory is present, but some usage/accounting checks are incomplete. This is an explicitly incomplete measurement record, not a certified complete numeric comparison.

Costs below use configured effective free-tier rates from pricing.json, not an audited invoice. Provider-reported monetary totals remain unknown where unsupported. List-price estimates are separate in the JSON report. Unknown provider usage stays unknown; it is never filled with zero.

| Configuration | Passed / 5 | Total effective USD | Effective USD/pass: cached / uncached / output | Cache hit rate | Median call seconds | Model switches | Summary calls |
|---|---:|---:|---|---:|---:|---:|---:|
| A | 2/5 | unknown | unknown / unknown / unknown | unknown | 7.283 | 0.000 | 0.000 |
| B | 1/5 | unknown | unknown / unknown / unknown | unknown | unknown | unknown | 0.000 |
| Best | 0/5 | unknown | undefined (0 passes) | unknown | 2.284 | 46.000 | 47.000 |

Cost per pass includes costs of all counted tasks, including failures, and is undefined when no tasks pass. Cached input means cacheRead; uncached input includes input plus cacheWrite. Failed network calls can make complete token and cost totals unknown.

Full trial walltime includes setup and verification; agent execution is shown separately. The counted matrix uses pinned runtime versions; historical recovery attempts are archived separately. Setup and verification time prevent attributing full-trial timing differences solely to routing.

| Official task | Config | Verifier outcome | Agent execution | Recorded calls | Unknown-usage records | Agent seconds | Full trial seconds | Switches |
|---|---|---:|---|---:|---:|---:|---:|---:|
| copier-org__copier-2646 | A | 1 | failed | 40 | 1 | 960.554 | 1208.616 | 0.000 |
| copier-org__copier-2646 | B | 0 | failed | 40 | 0 | 1807.420 | 2132.846 | unknown |
| copier-org__copier-2646 | Best | 0 | failed | 40 | 0 | 196.703 | 481.888 | 11.000 |
| nesquena__hermes-webui-330_interface | A | 0 | failed | 40 | 3 | 918.710 | 1212.280 | 0.000 |
| nesquena__hermes-webui-330_interface | B | 0 | failed | 40 | 0 | 751.910 | 933.640 | 0.000 |
| nesquena__hermes-webui-330_interface | Best | 0 | failed | 40 | 0 | 160.975 | 295.746 | 11.000 |
| olofk__fusesoc-776_interface | A | 0 | failed | 40 | 2 | 576.847 | 813.889 | 0.000 |
| olofk__fusesoc-776_interface | B | 1 | succeeded | 35 | 0 | 148.704 | 364.510 | 0.000 |
| olofk__fusesoc-776_interface | Best | 0 | failed | 40 | 3 | 687.483 | 913.839 | 6.000 |
| pyinfra-dev__pyinfra-1679_interface | A | 1 | succeeded | 31 | 8 | 418.696 | 586.577 | 0.000 |
| pyinfra-dev__pyinfra-1679_interface | B | 0 | failed | 40 | 1 | 1082.845 | 1310.458 | 0.000 |
| pyinfra-dev__pyinfra-1679_interface | Best | 0 | failed | 36 | 3 | 199.399 | 363.045 | 9.000 |
| sigma67__ytmusicapi-909_interface | A | 0 | failed | 40 | 1 | 1140.693 | 1374.850 | 0.000 |
| sigma67__ytmusicapi-909_interface | B | 0 | failed | 40 | 0 | 1812.822 | 2052.887 | unknown |
| sigma67__ytmusicapi-909_interface | Best | 0 | failed | 40 | 2 | 404.359 | 595.746 | 9.000 |

Best failed tasks that A passed: copier-org__copier-2646, pyinfra-dev__pyinfra-1679_interface.

Do not deploy on the strength of these runs. Best's repeated handoffs, request-limit stops and provider interruptions are retained in FAILURES.md. Unknown usage and estimator/permission limitations are disclosed in KNOWN_GAPS.md. Faster termination of a failed task is not evidence of faster successful delivery.

Reproduce the table with scripts/report-evaluation.py and runs/manifest.json. The machine-readable accounting report records source hashes, token buckets, configured/list costs, per-task timing and every validation issue. Smoke/tuning tasks do not appear in this results table. Independent known-response-only figures and their limits are in [evidence/final-observations.md](evidence/final-observations.md).

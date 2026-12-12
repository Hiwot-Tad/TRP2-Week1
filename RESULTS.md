# Held-out results

The 15 required A/B/Best runs are not complete at this source freeze. No pass rate, savings, latency comparison or final benchmark claim is available yet.

HELDOUT.md is the unchanged official five-task list. The runner writes real trial files under jobs/; the export and accounting scripts create committed runs/, traces/ and the results table only from validated evidence. Smoke and tuning checks are excluded from this report.

Costs will be computed from recorded token buckets and pricing.json, with configured effective free-tier rates labelled separately from list-price estimates and any provider-reported monetary totals. Billing has not been independently audited.

## Live status update, 12 December 2026 ~22:30 Africa/Nairobi

Run tag week1-final-r2, parallelism 2. 6 of 15 pairs attempted so far; 0 valid solver results. Every attempted trial ended `RuntimeError`, `reward: null`, with `valid_solver_results: 0` in jobs/runner-configs/week1-final-r2/attempts.json:

- nesquena__hermes-webui-330_interface: A, B, Best all failed.
- pyinfra-dev__pyinfra-1679_interface: A, B, Best all failed.

Root cause confirmed via `docker buildx history logs`: Docker image layer transfers are failing mid-stream (`short read: expected 313531900 bytes but got 192164299: unexpected EOF` pulling `swerebench/sweb.eval.x86_64.pyinfra-dev_1776_pyinfra-1679_interface`; the earlier Hermes failures showed the related `failed to copy: httpReadSeeker` error). No `sweb.eval.*` base images are cached locally, so every task re-pulls from scratch and the harness times out (~15m32s) waiting for a container that never started, surfacing as `Could not resolve container for compose service 'main'`. This is an infrastructure/network transfer problem, not a plugin or policy defect.

The controller was still running toward the remaining 3 tasks (copier-org__copier-2646, olofk__fusesoc-776_interface, sigma67__ytmusicapi-909_interface) when this update was written and was left running rather than killed mid-attempt. No table in this file is complete; do not read the above as a pass/fail benchmark claim — it is infrastructure failure evidence only.

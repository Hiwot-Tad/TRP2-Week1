# Known gaps

Current runtime freeze: policy 1.7.2 at e378a6e; Pi 1.10.0, Harbor 0.28.0, adapter 0.1.3. RESULTS.md identifies the counted final evaluation and its completion status. Historical evidence is preserved separately.

## What the evaluation can establish

- The final matrix uses the unchanged five official IDs and all three configurations. It repeats those IDs after generic runtime and quota repairs. Earlier outcomes are preserved under evaluations/frozen-v1 and evaluations/preflight-v170. No pristine single-shot or statistically significant general advantage is claimed.
- A uniform 40-request ceiling was selected to fit the supplied free quota, not from task labels. It can prevent an otherwise capable agent from finishing. Baselines retain that ceiling, the same catalog-based budget, bounded native work retries and disabled automatic compaction. They are not unrestricted default Pi.
- Native retries preserve each failed response and one shared task ledger. An error response without measured usage is not zero tokens. Complete token/cache or paid-list totals can remain unknown. Verifier outcomes are independent of execution status: a timed-out agent can still pass repository tests, and a fully metered policy stop remains a measured failure or pass according to the verifier.
- One trial per task/configuration cannot detect a small quality difference reliably. Free-service availability, the call ceiling and task timeouts limit generalization to Copperline's production workload. Smoke and offline tests do not establish task quality.

## Prices, estimates and cache

- Effective zero prices use the declared free NVIDIA route and the user's free Google account. Billing is not independently audited. Paid-list calculations are comparisons, not paid charges. NVIDIA's comparison rates use the paid OpenRouter equivalent; unpublished cache rates use stated fallbacks. Flash-Lite's input/output list-price ratios are 6x and 15.625x against that equivalent; the actual free-price ratio is not a savings claim.
- Engine ranking also uses SDK catalog rates (NVIDIA zero and Google published catalog rates), not the uniform account-effective free-price profile. It does not establish optimal paid-spend routing for these free accounts.
- Prefix size is serialized message bytes plus 8,192, not a tokenizer count. Maximum output is reserved. Estimates are conservative admission bounds rather than calibrated point forecasts. The shared 240-second TTL and prefix threshold are policy assumptions, not verified provider-specific cache lifetimes.
- Every summary switch now logs same-context stay/switch alternatives, but the engine does not aggregate the entire future summary-plus-work sequence into one switch candidate. Native summaries are metered separately and included in total costs. A summary comparison deliberately uses cold cache for its serialized request.
- The pinned-A receipt is a cold-cache list estimate on routed work-token counts, excluding summary calls. It does not reproduce a real A trajectory. Missing usage makes it null. In B's one-model observer, the generic pinned-A field actually uses B and must not be interpreted as A.
- Google quota waiting occurs after selection and is included in elapsedMs. Estimates can age while waiting; the cold budget reservation remains conservative. Latency forecasts of three/nine seconds are hand-set, and the 12-second target is a preference rather than a deadline.

## Routing, context and controls

- Summaries now use configured review tier 1 through Pi's native serialized-conversation helper. They do not replay foreign tool structures. Verbatim history and structured thinking are replaced by a lossy summary. Summaries cannot clear pending shell-work requirements; work and sensitive floors remain active.
- An initial 8,192-token cap may retry one completed, metered truncation at 16,384, under one 90-second deadline and physical-model limits. Summary provider failures do not retry. The previous NVIDIA summary strategy exhausted its caps/deadline in live probes; those failures remain documented.
- Automatic compaction is disabled; ordinary manual/model-driven compaction is cancelled in Best. There is no general context-window exhaustion recovery. Cross-task interactive continuation is less thoroughly tested than the single-prompt Harbor workflow.
- Fresh-context subtasks are explicit CLI runs with bounded specs and separate budgets, without automatic parent delegation or a shared parent ledger. Effort is fixed per tier rather than independently optimized within a model. NVIDIA reported reasoning despite requested off; off does not establish zero reasoning usage.
- Both engines are deterministic heuristics with uncalibrated confidence 0.5. Admission uses SDK catalog reservations rather than audited paid-spend verification. Provider failures can therefore consume a conservative reservation even when free access is configured.
- Best's file/shell guards differ from A/B. This limits an isolated model-choice interpretation. Path checks are heuristics, not a security boundary against a concurrent adversary; review-tier bash can access paths outside file guards. Manual selection outside the virtual router leaves its budget domain.

## Quota, evidence and platform

- The supplied Flash-Lite dashboard showed 500 RPD, 15 RPM and 250k TPM. The final 40-request ceiling bounds A plus Best to 400 logical dispatches; probes and an earlier retained preflight also used requests. Other account activity and provider accounting are external to this bound.
- The Google gate is per process, with conservative 14-request/240k-input limits per 65 seconds. Successful reported usage adjusts reservations; failures retain conservative estimates. The final runner is serial and waits between Google trials. Separate clients sharing the project are not coordinated.
- A selected route can be cancelled while waiting before network dispatch. Such an unsettled attempt stays unknown rather than becoming fabricated zero usage. Whole-run totals and switch counts are not certified when responses are missing.
- Traces retain filtered engine inputs, scalar estimates, decisions and usage, not complete transcripts or every internal cache hash/counter. They cannot exactly replay arbitrary TTL/context/cooldown changes. Full ATIF conversion is not provided.
- Adapter 0.1.3 captures available journals in finally while preserving original exceptions. A timeout can still leave a prefix rather than a final receipt. Two older prefixes were recovered from read-only Docker checkpoints; their provenance is explicit. No prefix is presented as a complete ledger.
- The standalone Dockerfile uses a mutable Node 24 tag. The installer pins Node 24.24.0 and Pi release manifest checksums. The optional runtime archive is locally built x64 with its own SHA-256; general cross-architecture compatibility is not proven. Hashed evidence bytes are protected from Git line-ending conversion.
- Pinned Pi dependencies reported a high-severity ws finding and lower-severity dependency findings; no forced upgrade was applied. Credential scans are bounded checks, not a security audit.
- Predictions remain unchanged at 0.30/0.10/0.45. Their pre-held-out commit does not prove the earlier Wednesday deadline. Exact qualifying mechanisms and limited exposure must be respected; newly observed failures are not retroactively renamed as predicted events.

All actual failures and source provenance remain in FAILURES.md and the submitted runs. Current accounting validation can be stricter than a task's verifier result; read status labels and unknown values explicitly.

## Final measurement limits

All 15 final outcomes are present, but numeric accounting is incomplete. A has 15 unknown response records, Best eight, and B one plus two incomplete timeout journals. Strict checks also flag receipt and Harbor-total reconciliation differences. runs/accounting.json retains each issue. Best recorded 47 summaries and 46 switches, consuming its shared request allowance; its zero passes do not support deployment or savings. The forecast score uses observed non-occurrences and limited exposure, not proof of absence.

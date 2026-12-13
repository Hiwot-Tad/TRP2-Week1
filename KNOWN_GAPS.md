# Known gaps

Current source: policy 1.7.2, Pi 1.10.0, Harbor 0.28.0, adapter 0.1.3. RESULTS.md and runs/accounting.json control the final run inventory and measurement status. This document does not certify successful task completion or audited spending.

## Evaluation and costs

- Google 503 responses have stopped real A and Best trials. Unmeasured error-response token fields are not accepted as zero usage. Complete costs/cache totals can remain unknown even when a verifier score exists. The snapshot export preserves these failures; it is not strict numeric completeness.
- A native NVIDIA handoff summary exhausted its 2,048-token cap on Hermes, copier and fusesoc. Those are plugin failures, retained as scored failures. Pyinfra completed a summary and attempted the Google dispatch, which returned 503; this does not validate successful current-pool cross-provider generation. The successful six-call historical handoff used the older OpenRouter pool/policy, not current NVIDIA.
- Effective zero prices rely on the declared free NVIDIA route and user-declared Google free account. Billing was not independently audited. Paid-list comparisons use the OpenRouter Nemotron equivalent, not paid NVIDIA charges; unpublished cache-write/read rates have stated fallbacks. The 15x input / 23.4375x output comparison is list pricing, not measured savings.
- One trial per task/configuration cannot detect a small pass-rate change reliably. Availability and harness failures confound quality comparisons. No savings, deployment readiness or general accuracy advantage is established.
- The earlier B ytmusicapi run used network installation; later runs upload a checksum-verified archive with the same pinned platform versions. Full trial time includes differing setup costs; agent execution is reported separately. Preserve the earlier B result rather than replacing its reward 0.

## Routing and context

- Prefix size is serialized message bytes plus an 8,192-token allowance, not a real tokenizer count. Estimates reserve maximum output; they are conservative admission bounds, not calibrated point forecasts. The shared 240-second cache TTL and minimum prefix threshold are policy assumptions, not verified provider-specific cache lifetimes. Observed cache-token credit does not establish universal reuse across effort changes.
- Candidate estimates price the next physical work call. Expected native-summary overhead is not added to the engine's switch candidate; the summary is metered separately in actual costs. The pre-compaction preview is not emitted as a decision. After compaction the next decision prices the summarized prefix. The saving threshold therefore does not represent end-to-end switch economics.
- The pinned-A receipt is a cold-cache list-price estimate using routed work tokens, excluding summaries. Actual A has different prompts, tokenization and behavior. In B's one-model observer, the generic pinned-A field actually uses B and must not be interpreted as A.
- Automatic compaction is disabled, and ordinary manual/model-driven compaction is cancelled in Best. Native provider-handoff compaction is implemented; there is no general context-window exhaustion recovery. It replaces verbatim history, tool structures and thinking with a lossy summary; failure can stop the task.
- Fresh-context subtasks are explicit CLI runs with bounded file specs, separate budgets and no shared parent ledger. There is no automatic parent delegation. Effort is a fixed setting per policy tier, not independently optimized within a model. NVIDIA reported reasoning tokens despite requested off; off does not prove zero reasoning usage.
- The two engines are deterministic heuristics with confidence 0.5, not calibrated probabilities. Three/nine-second latency forecasts are hand-set; the 12-second target is a preference, not a deadline. The USD 2 admission ledger uses SDK catalog reservations, not actual paid-spend verification.
- Best's tool guards differ from A/B. Baselines also retain the same ledger budget/request limits, bounded native work retries and disabled automatic compaction; they are not unrestricted default Pi. These controls limit an isolated model-routing interpretation. The launcher allows two native Pi work retries with shared per-task accounting; provider-level hidden retries remain disabled. Native summary retries cover metered truncation only. The final controller runs serially with Google pacing and an inter-trial cooldown.
- Path checks are filesystem heuristics, not a security boundary against a concurrent adversary. Review-tier bash can access paths outside file-tool guards. Manual model selection outside the virtual router leaves its budget domain.

## Evidence and platform

- Traces retain filtered engine inputs, scalar estimates, decisions and reported usage, not full original transcripts or all internal cache hashes/counters. They cannot exactly replay arbitrary TTL/context/cooldown changes. Missing original fields are not fabricated during export.
- Agent execution timeouts can prevent the adapter's normal post-execution download. Read-only numeric journal checkpoints are retained locally for long runs. A recovered prefix must be labelled incomplete and is not a final receipt or proof of complete usage.
- The standalone Dockerfile uses a mutable Node 24 tag. The installer checks Node 24.24.0 and Pi release manifest checksums; the optional packaged runtime is local x64 and checked by archive SHA-256. Cross-architecture task-image compatibility is not generally proven. Full ATIF conversion is not provided.
- The pinned Pi dependency installation reported high-severity ws and lower-severity dependency audit findings. No forced upgrade was applied. See evidence/installer-smoke.txt; no security-audit claim is made.
- Original probabilities remain 0.30/0.10/0.45. Commit 3ae991b precedes held-out execution, but does not prove a pre-Wednesday timestamp. The unbuilt Copperline-v0 forecasts do not map automatically to this implementation; exact triggering conditions and limited exposure must be respected. Never backdate or redefine a forecast to match a new failure.
- The current tests cover synthetic policy/accounting behavior, not task quality: 46 router tests and 61 Python tests pass. Credential scans found no saved key matches in the checked files/history, but do not certify that arbitrary external systems never saw a credential.

Historical setup/availability failures and their provenance remain in FAILURES.md. Raw local Harbor jobs are retained; sanitized submitted exports must be read with their evidence-status labels.

## Current quota and repair status

Policy 1.5.0 follows the first evaluation and repairs summary-cap handling with a clamped 8,192-token first attempt and one 16,384-token retry under a shared deadline. Its non-heldout smoke completed a 2,910-token summary, then Gemini 3.8 Flash returned an explicit 20-requests-per-day free-tier quota error. This is distinct from the earlier 503s. No revised held-out result exists for 1.5.0.

Gemini 3.5 Flash-Lite passed a separate two-call same-model SDK tool round trip using the existing Google key. SDK catalog input/output rates are 0.30/2.50 per million, versus the Nemotron paid equivalent 0.05/0.16 (6x/15.625x). Quota, live cache reuse and full cross-provider Pi/Harbor behavior for that candidate are not verified; it has not replaced the executable pool. No further inference is started while the user's rate-limit report is being clarified.

## Final revision 1.7.2

The executable pool now uses Google Gemini3.5Flash-Lite, whose supplied dashboard showed500RPD,15RPM,250kTPM; SDK tool-roundtrip passed. The old Gemini3.8Flash20RPD quota is not worked around with extra keys. Final scheduling is serial, with a40-request ceiling for every configuration and a maximum400logical Google dispatches across A and Best. An earlier retained preflight and probes consume some of the remaining allowance; provider quotas and unrelated account use remain externally controlled.

A real Docker smoke of the review-summary path completed fourcalls, one switch, one cache reset and answer42 without unknown usage. A network-disabled real-Pi probe confirmed that a503 retry keeps one ledger with two recorded attempts and one receipt. Neither is a SWE task result. Summaries now use configured reviewtier1 through Pi's native plain-text serialization, retain work floors and cannot clear shell-work requirements. New summary-switch decisions log both same-context stay and switch counterfactuals, but the engine still does not add all future handoff overhead to its candidate.

Quota waiting happens after selection and is included in elapsedMs; estimates may age during that wait. Cold reservations remain conservative. The gate is perprocess; serial scheduling and cross-trial cooldown are required. Repeated evaluation follows generic runtime/quota repairs; first results are preserved, and no pristine single-shot or statistically significant advantage is claimed. Current revised task outcomes are pending in RESULTS.md.

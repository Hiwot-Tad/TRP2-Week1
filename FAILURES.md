# Failures and unresolved evidence

Snapshot: 12 December 2026, before any completed held-out comparison. These are development observations. A subsequent success does not erase an earlier failed attempt.

| Observation | Evidence | Interpretation and remaining limit |
| --- | --- | --- |
| Direct cross-provider tool history failed. | [Shell-switch journal](evidence/shell-switch-smoke.jsonl); [separate Gemini diagnostic](evidence/cross-model-gemini-3.8-flash-2026-12-12T16-16-21-575Z.json). | Parent observed HTTP 400 missing thought_signature in CLI output. The shell journal records stopReason=error, measured=false and unknownUsage=1, but not the HTTP error text. The separate diagnostic preserves the signature message. This is a real provider-history incompatibility, not a catalog disappearance. |
| First native-handoff attempt failed after a successful summary. | [Journal](evidence/shell-native-handoff-smoke.jsonl). | Parent observed Google 503 UNAVAILABLE. The receipt records an unsuccessful Google call and unknown usage; the status text is not in that journal. It is not a passing task or proof that Google accepted all history semantics. |
| Baseline A greeting failed. | [A journal](evidence/baseline-a-smoke.jsonl). | Parent observed Google 503. Receipt: zero successful calls, one unknown usage, final error. B's greeting success cannot turn A into a valid comparison. |
| Google 2.5 replacement probes were unavailable to this user. | [Flash probe](evidence/cross-model-gemini-2.5-flash.json), [Flash-Lite probe](evidence/cross-model-gemini-2.5-flash-lite-2026-12-12T16-14-31-309Z.json). | Both preserve 404 responses stating these models were no longer available to new users. Negative availability evidence, not successful alternative routing. It does not establish the protected-review stale-selection criterion in the original forecast. |
| Other attempted Google replacements also rejected foreign tool history. | [3.5 Flash-Lite](evidence/cross-model-gemini-3.5-flash-lite.json), [4 Hydrogen](evidence/cross-model-gemini-4-hydrogen-2026-12-12T16-16-51-813Z.json). | Recorded signature errors do not support a universal payload-compatibility workaround. |
| Model omitted the required newline and claimed otherwise. | [Verifier output](evidence/harbor-smoke/trp2-smoke-diagnostic-2/verifier/test-stdout.txt), [reward 0](evidence/harbor-smoke/trp2-smoke-diagnostic-2/verifier/reward.txt), [artifact](evidence/harbor-smoke/trp2-smoke-diagnostic-2/artifacts/workspace/greeting.txt), [assistant claim](evidence/harbor-smoke/trp2-smoke-diagnostic-2/agent/pi-stdout.txt). | Artifact bytes are 68656c6c6f (hello without a newline), despite a claim that a newline was present. This is observed output/verification failure; these files do not establish plugin causation. |
| Direct NVIDIA initial roundtrip failed its strict output check. | [SDK evidence](evidence/nvidia-pi-roundtrip.json). | Two protocol calls completed, but passed=false. The subsequent [explicit-format confirmation](evidence/nvidia-pi-roundtrip-confirmation.json) passed with exact answerText 14 across two SDK calls. The initial failure remains recorded; neither result tests NVIDIA → Google handoff. Reasoning usage was 18/15 tokens despite requested off; do not equate that request setting with no reasoning. |
| Native compaction commit was initially observed through the wrong API. | [Offline branch-observer probe](evidence/boundary-probe.jsonl), [successful historical handoff](evidence/shell-native-handoff-smoke-2.jsonl). | entry_appended is an SDK session.subscribe event, not an extension pi.on event. Parent fixed cache resets by observing new committed compaction IDs through ctx.sessionManager.getBranch() before virtual routing and deduplicating. The successful historical trace has two resets. |

The successful historical handoff used OpenRouter and policy 1.3.0. It does not validate current direct-NVIDIA policy 1.4.1. Native compaction adds real model calls and latency; both summary calls must remain in accounting. The newer cooldown and summary deadline/output caps need current-pool live validation. Actual provider spend is unknown wherever usage is catalog-derived or absent; an error response with zero token fields is not proof of zero paid spend.

## Original forecast correspondence

Read [PREDICTIONS.md](PREDICTIONS.md) with its original conditions and Copperline-v0 assumption. The probabilities below are unchanged. No observation is forced into a forecast merely because its name resembles an incident.

| Original forecast | Probability | Present correspondence |
| --- | ---: | --- |
| Refund review dispatched below required tier because of incompatible/missing policy fields | 0.30 | No qualifying protected-review dispatch is established by these smoke records. The signature failure is outside this forecast. |
| Premium route disappears; continued stale selection fails a protected review during a route change | 0.10 | A 503 outage alone explicitly does not count. The 404 availability probes do not demonstrate the required protected-review stale-selection sequence. |
| Missing cache-read usage treated as zero, producing a cost error that affects routing/budget | 0.45 | Cost provenance and unknown-value handling required correction, but no evidence here establishes that exact missing-cache-read-to-decision causal chain. Catalog-versus-actual differences alone do not satisfy it. |

These are correspondence assessments, not settled binary outcomes or a retrospective rewrite of predictions. The complete tuning/held-out observation window and applicability to the changed implementation remain unresolved. Brier scoring is pending; no score or grade is fabricated.

Forecast timing disclosure: the final [pre-held-out appendix](PREDICTIONS.md) retains the original probabilities, but the original draft was uncommitted and has no Git timestamp proving the Wednesday cutoff. This limits the preregistration claim; it must not be backdated.

## Official evaluation setup failures

The initial week1-final controller encountered a Windows Unicode console error and concurrent registry-package extraction collision. No successful held-out solver result was established. The same plugin source was retained; only the controller was corrected to emit UTF-8 and prepare local task packages before parallel execution (commit d63bf10). Original attempts are retained locally in jobs/runner-configs/week1-final/attempts.json and its job logs; the corrected launch is week1-final-r2. No grade or pass result is inferred from either setup failure.

## week1-final-r2 Docker transfer failures (new, 12 December 2026 ~22:30 Africa/Nairobi)

After the corrected launch, 6 of 15 pairs ran to completion of the *attempt* (not the task): nesquena__hermes-webui-330_interface (A, B, Best) and pyinfra-dev__pyinfra-1679_interface (A, B, Best). All six recorded `exception_type: RuntimeError`, `reward: null` in jobs/runner-configs/week1-final-r2/attempts.json. `docker buildx history logs` for the pyinfra build (build id `0zleia6s8bvg9bb8842wb650y`) shows the actual cause: a base-image layer pull aborted mid-stream — `short read: expected 313531900 bytes but got 192164299: unexpected EOF` on `docker.io/swerebench/sweb.eval.x86_64.pyinfra-dev_1776_pyinfra-1679_interface`. The Hermes trials show the related BuildKit error `failed to copy: httpReadSeeker: failed open: no active sessions`. `docker images` confirms no `sweb.eval.*` image is cached locally, so every attempt re-pulls large layers from an apparently unreliable network path and fails before a container ever starts; harbor's own harness then times out after ~15m32s (pyinfra: ~9m44s) and raises `RuntimeError: Could not resolve container for compose service 'main'` because the service never came up. This is a Docker registry/network transfer reliability issue on this machine, independent of the frozen plugin/policy source. No plugin or task-image compatibility conclusion follows from these six attempts; they are infrastructure failures, retained here with their real logs under jobs/runner-configs/week1-final-r2/*.log.

## 13 December recovery: dependency preflight

All 15 week1-final-r2 jobs ended with infrastructure exceptions before valid solver results. During the next recovery, direct image pulls made the base images locally available. The first pinned-B ytmusicapi recovery trial then reached agent setup and failed with `Unknown system dependencies: ca-certificates`. The adapter incorrectly supplied OS package names to Harbor's named-dependency helper. Adapter 0.1.1 requests the supported `curl` dependency only; the official task images already provide tar and certificates (their own setup uses curl). No routing-policy or model-selection code changed, and PREDICTIONS.md remains frozen. The failed trial is retained under jobs/week1-recovery-20261213-B-sigma67__ytmusicapi-909_interface. This setup exception is excluded from task success rates.

## Frozen evaluation: native handoff summary exhausted its token cap

On 13 December, Best's Hermes trial ran two fully metered NVIDIA calls. The first produced a tool request. The second, a native handoff summary before the policy-required upgrade, returned `stopReason: length` with 2,048 output tokens. Pi rejected the incomplete summary; the plugin recorded `native-provider-handoff-summary-failed`, exited 1 and the verifier recorded reward 0. No Google call or physical model switch occurred. This is an observed plugin failure, not a pre-solver setup failure. Its completed call usage and costs must remain in the evaluation. The frozen router is not changed or rerun to replace this result.

The summary cap was intended to bound handoff overhead, but the tested NVIDIA route can consume the cap before producing a complete usable summary. Requesting effort off did not prevent this. This does not match any original forecast's exact trigger: it is an additional unpredicted failure. Source trial: jobs/week1-recovery-20261213-r2-Best-nesquena__hermes-webui-330_interface.

## Complete first frozen matrix (policy 1.4.1)

All 15 shared-task/configuration pairs were attempted. Verifier passes were A 0/5, B 1/5 and Best 0/5. The pass is B on fusesoc, whose agent nevertheless timed out; task-test outcome and execution status are distinct. Both B copier and B fusesoc hit the 1,800-second command limit before the adapter downloaded its journal. Read-only checkpoints preserve 53 and 37 completed usage records respectively, with no final receipt; their provenance is exported and whole-run totals remain unknown. Original result and agent metadata were not rewritten.

All five A runs ended on Google 503 errors. Best exhausted the native 2,048-token summary cap on Hermes, copier, fusesoc and ytmusicapi. On pyinfra, a complete NVIDIA summary was followed by a Google dispatch attempt that returned 503. No successful Google generation after a current-pool handoff is established.

The entire first evaluation is preserved at evaluations/frozen-v1/, including a portable manifest, result/receipt files, verifier evidence, traces, independent observed-usage accounting and recovery provenance. Later engineering repairs are not retroactively presented as the source that produced these outcomes.

## Final policy 1.7.2 evaluation, completed 14 December 2026

All 15 first planned trials are retained in runs/manifest.json; source freeze e378a6e. Verifier passes: A 2/5, B 1/5, Best 0/5. A passed copier and pyinfra; B passed fusesoc. A copier passed tests despite a runtime error. No failed final trial was replaced. Earlier evaluations are retained separately.

| Best task | Recorded calls | Summary calls | Physical switches | Provider error records | Final recorded condition |
|---|---:|---:|---:|---:|---|
| copier-org__copier-2646 | 40 | 11 | 11 | 0 | request-limit observed; request-limit |
| nesquena__hermes-webui-330_interface | 40 | 11 | 11 | 0 | request-limit observed; request-limit |
| olofk__fusesoc-776_interface | 40 | 6 | 6 | 3 | request-limit observed; native-provider-handoff-summary-failed |
| pyinfra-dev__pyinfra-1679_interface | 36 | 10 | 9 | 3 | native-provider-handoff-summary-failed |
| sigma67__ytmusicapi-909_interface | 40 | 9 | 9 | 2 | request-limit observed; Routed Pi exited with status 1 |

Repeated handoffs are an observed router weakness: 47 summary calls across 196 recorded Best dispatches, with 46 physical model switches. The generic shell-review floor and later step-down repeatedly require native summaries and replace detailed history with summaries. This consumes a shared 40-call allowance without completing a task. The traces establish overhead and the observed stops; they do not prove what an unrestricted router would have achieved.

Best pyinfra ended on a failed Google summary response. Hermes and copier reached request-limit with all 40 recorded usages known; fusesoc and ytmusicapi also record request-limit alongside earlier provider errors. Baseline B copier and ytmusicapi exceeded the execution timeout and have incomplete journals. Unknown usage and receipt/Harbor reconciliation issues remain in runs/accounting.json; they are not repaired by substituting zeros or editing original evidence.

These additional failures do not satisfy the three forecasts merely because they involve routing or metering. No observed dispatched Best record is below its logged floor. No protected-review stale-catalog sequence or missing-cache-read-as-zero decision chain was established. The observational Brier calculation is 0.1008333333 for three recorded non-occurrences, with limited exposure and incomplete journals; it is not proof that these failures are impossible.

Independent known-response subtotals are in evidence/final-observations.md and runs/observed-usage.json. Complete costs and cache totals remain unknown. Unknown execution accounting limits this submission even though all task/configuration outcomes are present.

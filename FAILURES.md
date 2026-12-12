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

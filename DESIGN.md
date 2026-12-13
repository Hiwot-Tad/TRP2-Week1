# Design

Policy 1.7.2 runs inside Pi 1.10.0, through Harbor 0.28.0 and adapter 0.1.3. The pool is direct NVIDIA Nemotron 3.5 Lightning / off and Google Gemini 3.5 Flash-Lite / low. A/B use Pi default effort, without an override. The runtime installer pins Node 24.24.0 and release checksums.

## Engines and policy

`core.mjs` exposes two engines behind one interface: receive previous tier, eligible candidate costs, policy and trusted session signals; return tier, confidence and reason. Threshold prefers the lowest eligible tier. Cache-aware minimizes the next-call estimate and retains the previous eligible tier when savings are below USD 0.002. Confidence 0.5 is explicitly uncalibrated.

Policy filters availability, floors, pin, budget, cooldown and latency preference before advice, then rejects advice outside the eligible pool. Sensitive file paths, review-only shell execution, two tool errors or three repeated edits can raise the floor. Two clean non-edit tool batches clear transient pressure. Three matching successful work responses are required before automatic step-down; errors and summaries do not advance that count. Work summaries cannot clear shell requirements. Catalog-based budget USD 2 and 40 admitted slots apply equally to A/B/Best.

## Routing levels and context

`pi.mjs` registers a virtual model whose callback selects a physical model and effort before each request. Pi assembles ordinary system, tool and conversation context. The plugin does not rewrite provider payloads.

At a completed tool boundary, a provider/model change triggers Pi's native conversation serializer and summary helper on configured review tier 1. This produces plain-text summary input rather than replaying foreign function-call structures. Every summary attempt is separately routed, reserved and metered. Caps 8,192?16,384 permit one metered truncation retry under a shared 90-second deadline, including quota waits. Provider failures do not qualify. Only a complete summary commits a native compaction with firstKeptEntryId=null. Before the next route, committed entry IDs clear cache state exactly once.

Compaction replaces verbatim messages, tool history and structured thinking with a lossy summary. Normal switches also lose another model's structured thinking. Ordinary manual/model-driven compaction is cancelled and automatic compaction disabled; general context exhaustion recovery is not implemented.

`launch.mjs subtask <spec>` creates a fresh process with a written goal, acceptance conditions and at most 12 explicit file paths in 4 KiB. It receives that spec instead of parent history, uses file-scoped tools and a separate budget. Automatic parent delegation and a shared parent ledger are absent.

## Switch economics and pacing

The estimate is `(reused?cacheRead + uncached?max(input,cacheWrite) + maxOutput?output)/1e6`. Prefix units are serialized bytes plus 8,192, not tokenizer counts. Cache credit requires matching message hashes, provider/model/effort, age below 240 seconds, at least 1,024 reused units and observed cache-token credit. Admission reserves a cold maximum-output call. Summary switches log both same-context alternatives, but future summary-plus-work cost is not aggregated into engine advice.

Google pacing allows 14 requests and 240k estimated input tokens per 65 seconds; successful reported prompt usage adjusts reservations. Failed replies retain conservative reservations. Serial trials include cross-trial cooldown. Waiting follows selection and counts in elapsedMs, so estimates can age. Native Pi work retries allow two consecutive retries after an error, reset after success, within one ledger and slot ceiling. Hidden provider retries remain disabled.

## Verification and evidence

The real-SDK offline boundary probe verified next-request physical selection, native compaction and cache reset. A current-pool Docker smoke completed four calls, one switch, one reset and answer 42; an offline native-retry probe verified two attempts in one ledger. These establish protocol behavior, not SWE quality. The first evaluation and later instrumentation preflight remain archived; final source `e378a6e` was frozen before its new complete matrix.

`task.mjs` joins decisions and usage by task ID/sequence, preserves unknown values, and emits receipts, `/route` explanations and a labelled pinned-A estimate. Adapter finally-capture preserves execution exceptions and incomplete prefixes. Exports add actual verifier outcomes. Provider amounts, SDK catalog costs, configured free rates and paid-list comparisons remain separate. Best adds guards that baselines omit, limiting isolated model-choice attribution. Further limits are in KNOWN_GAPS.md.

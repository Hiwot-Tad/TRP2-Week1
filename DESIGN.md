# Design

The harness separates a pure routing core, a task ledger, Pi integration, and Harbor evidence collection. Policy [1.7.2](routed/policy.json) selects direct NVIDIA Nemotron economy/off and Google Gemini 3.5 Flash-Lite review/low. Its constants are explicit implementation choices; confidence 0.5 is an uncalibrated heuristic.

## Dispatch and task state

[core.mjs](routed/core.mjs) receives available physical models, hashed transcript prefixes, state, time and policy. Threshold and cache-aware engines share admission checks and return the same advice shape. Floors reflect sensitive paths, shell review and finalized tool pressure. Cold reservations enforce the catalog-based budget; warm estimates influence selection. Three matching successful same-model work responses are required before automatic step-down.

[task.mjs](routed/task.mjs) permits one pending request and joins decisions to usage by task ID and sequence. It reconciles reported token buckets and costs, retains reservations for unknown accounting, tracks cache identity, and closes after mismatched model identity. Each fresh task has its own budget; there is no parent-wide delegation ledger.

[pi.mjs](routed/pi.mjs) registers trp2/routed using Pi's virtual-model API. The route callback returns a physical model and requested thinking level before dispatch, including continuations. Pi builds the actual provider payload. Tool hooks guard file targets and review-only bash before execution, then observe finalized results. The process retains manual pin and sensitive-floor state across task ledgers. Available models and authentication come from Pi's registry.

## Context integrity

At a completed tool boundary, the turn_end handler previews the next physical model. When it changes, Pi's native summary helper runs on the configured review model through a metered stream: no tools, initially at most 8,192 output tokens and one shared 90-second deadline. One completed, metered truncation may retry from the original context at up to 16,384 tokens; both caps are clamped to the physical model limit. Each attempt reserves and settles separately, and provider/unknown failures do not retry. Summary usage is a real inference call, not hidden overhead.

The handler returns a native compaction entry with firstKeptEntryId=null, retaining its summary instead of replaying foreign tool structures. It includes pending turn entries in the projected context and continues the original task. Before the next virtual dispatch, scanning the committed session branch invalidates cache state once per compaction ID. This avoids depending on entry_appended being an extension callback; the offline protocol probe observed the committed entry without a session_compact event. Summary failures close the task. Ordinary compaction remains cancelled in Best and automatic compaction is disabled.

The six-call live switching smoke validated this path with the earlier OpenRouter/Google pool, including two model switches and two cache resets. It does not prove direct NVIDIA/Google switching or heldout performance.

## Baselines, isolation and Harbor

[launch.mjs](routed/launch.mjs) isolates Pi configuration and disables hidden provider retries and automatic compaction, image forwarding, project context and automatic extension/MCP/skill discovery. It enables read/bash/edit/write. Best loads the router; A/B load an observer and pin the highest/lowest physical tier without rewriting messages. Baseline tool guards differ from Best, as documented in POLICY.

A bounded subtask uses a fresh process and a validated file spec rather than copying the parent's transcript. The Harbor BaseInstalledAgent adapter installs checksum-verified Node 24.24.0 and Pi 1.10.0 when necessary, uploads the implementation, runs inside Harbor's environment, and downloads receipts plus stdout/stderr. Harbor supplies task isolation and verification. General heldout-image compatibility remains under evaluation.

## Evidence and provenance

Journals contain decisions, usage, model mix, cache rates, normalized costs, provider-only totals, separate model/effort changes, failures and a labeled cold-cache list counterfactual. They omit transcript text and tool arguments. Harbor exports may contain richer logs and need credential review.

The runner records source/prediction hashes and explicit trial paths. The summarizer validates the five official IDs × A/B/Best, identity, configuration, execution, receipt reconciliation and usage completeness. With versioned pricing it computes token costs at configured effective and list rates; billing is not independently audited. Provider and SDK monetary observations remain separate.

Code and tests were authored here; no archive implementation or results were copied. The official heldout list is committed. Source and predictions were frozen before the week1-final launch; predictions retain their historical tuning context and are not claimed as independently proven pre-Wednesday forecasts.


Policy 1.7.2 follows the preserved first evaluation. An increased NVIDIA summary cap still exhausted its deadline, so summaries now use the configured review model through Pi's native serialized-conversation helper. No foreign tool-call payload is replayed. Floors remain active; a summary cannot clear pending work requirements. Google Flash-Lite passed its own tool round trip and the user supplied 500-RPD quota evidence. Both baselines and Best use the same 40-request ceiling and Google quota gate. Waiting follows the logged selection, so elapsed time includes pacing and cache estimates can age while waiting; the cold budget reservation remains conservative. The adapter downloads journals in finally, marks prefixes incomplete and preserves the original exception. Historical outcomes remain separate from this revision.

Native work retries allow up to two consecutive retries, reset after success, within one task budget and slot ceiling. Baselines retain Pi default effort rather than policy low/off effort. Successful cooldown responses are stop, length or toolUse; errors and summaries do not advance that count. Selection/reservation occurs before quota waiting, and a wait can consume a slot without network dispatch. Summary deadlines include that wait.

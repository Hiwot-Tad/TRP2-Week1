# Routing policy

The executable source is [routed/policy.json](routed/policy.json), version 1.7.2, together with [core.mjs](routed/core.mjs), [task.mjs](routed/task.mjs), [pi.mjs](routed/pi.mjs), and [paths.mjs](routed/paths.mjs). These rules describe Best; A/B differences are explicit below.

| Tier | Physical provider / model | Requested effort | Latency forecast |
|---|---|---|---|
| economy (0) | nvidia / nvidia/nemotron-3.5-lightning-30b-a3b | off | 3 seconds |
| review (1) | google / gemini-3.5-flash-lite | low | 9 seconds |

A model is available only when Pi supplies the physical registry entry, positive integer output limit, four finite nonnegative catalog rates, and configured authentication. Unavailable models are excluded; there is no silent replacement provider.

## Floors, tools and recovery

Best enables read, edit, write and bash. File guards resolve paths inside the real workspace and reject unrecognized file tools, ambiguous characters, traversal, recognized credential components, symlinks, hard-linked files and nonregular targets. Write may create missing targets after checking existing ancestors; edit/read require existing files. Sensitive component words are exactly auth, oauth, iam, authentication, authorization, security, permissions, billing, migrations and payments.

Sensitive access requires review. An economy attempt is blocked before execution and makes the process's sensitive floor persistent. A sensitive path in a file-scoped spec raises the floor before its first request. All bash requires review and is denied in file-scoped subtasks. An economy bash attempt requests review for the next call; a successful assistant response at review clears this transient shell requirement. User-bash is disabled in Best.

Two finalized tool errors or three successful writes/edits to the same canonical path raise the floor. A standalone rg/grep command returning 1 is a search miss when its command contains none of the checked shell-composition characters; other failed commands count as errors. Two consecutive nonempty, error-free batches without edits clear tool-error and repeated-edit pressure. No-tool batches do not clear it. Recovery never removes the sensitive floor. A manual pin below the floor blocks admission.

Automatic step-down is disallowed until three matching successful work responses on the same physical provider/model. The next matching successful work response on a different physical model starts that work count again. Summary calls do not advance it. Here successful means a matching stop, length or toolUse response. Errors neither advance nor reset the work count, and summaries do not advance it. A manual pin bypasses this cooling rule, but not budget, availability or the work floor.

## Admission, cache and engines

Each task has a USD 2 admission budget and at most 40 admitted request slots, including handoff summaries. Each transcript message is hashed; its serialized UTF-8 byte length is the size proxy. Input estimation adds an 8,192-token allowance and reserves the model's maximum output. A cold reservation prices all estimated input at the highest input/cache-write/cache-read catalog rate. Dispatch requires charged cost plus that reservation to fit the budget. Reservations use SDK catalog rates, independently of the reporting pricing profile.

Cache credit requires identical provider/model/requested effort, matching leading message hashes, age below 240 seconds and a minimum 1,024 reused tokens. Credit is capped by observed cache-read plus cache-write tokens. The warm estimate prices remaining input at max(input, cache-write), reused input at cache-read, and output at the output rate. Admission still uses the cold reservation. Successful, matched and measured responses reporting cache activity can establish a cache estimate; compaction clears it.

Eligible routes satisfy the work floor, cooling rule and optional pin. Among budget-admitted candidates, the 12-second forecast target excludes slower candidates when any timely candidate exists. Otherwise slower routes remain allowed and log target-exceeded. This is a preference, not a runtime deadline.

Threshold chooses the lowest eligible tier. Cache-aware chooses the least estimated next-call cost, retaining the previous eligible tier when the saving is below USD 0.002. Advice includes a reason and confidence 0.5, explicitly uncalibrated. Missing/out-of-range confidence or a tier outside the candidate pool blocks dispatch.

One call may be pending at a time. Completion reconciles the reservation against measured Pi cost; unknown accounting charges at least the reservation. A mismatched assistant provider/model closes dispatch. Budget figures are admission accounting, not audited billing.

## Native provider handoff

After a completed tool turn, Best previews the next work route. A physical provider/model change triggers Pi's native generateSummaryWithUsage helper on the configured review-tier physical model. The helper receives the projected context including pending turn entries. Its no-tools call is logged as decision.purpose=handoff-summary, initially capped at 8,192 output tokens, clamped to the physical model limit, with one shared 90-second deadline, and consumes normal budget/request allowance.

A completed, metered summary ending at its token cap may retry once at up to 16,384 tokens, clamped to the physical limit. Both attempts regenerate the original context and are separately reserved and settled. There are at most two attempts, and only a complete summary can become a compaction. Provider errors, unknown usage, thrown streams, cancellation and budget rejection do not qualify for this retry. Caller cancellation is combined with the shared deadline.

Summary calls use configured tier 1 and obey the current work floor. They have no tools and cannot clear the pending shell-work requirement. Only a successful review-tier work response clears that transient requirement; the sensitive floor remains persistent. A missing configured summary model stops the handoff. The turn_end handler returns a native compaction entry with firstKeptEntryId=null only after a complete summary, then continues the task. Committed compaction IDs deduplicate cache invalidation. Failure stops the task; ordinary compaction remains cancelled.

## Free-tier request pacing

Google calls, including summary attempts, share a per-process gate: at most 14 requests and 240,000 estimated input tokens per rolling 65 seconds. The initial input estimate is serialized bytes plus 8,192; subsequent estimates use the last reported prompt tokens plus positive byte growth. Reported input includes cached reads/writes. Successful replies replace the token reservation with reported usage; failed or missing replies keep a conservative reservation. A single estimate above the local token ceiling fails closed. Waiting does not rewrite context. Quota waits are logged and included in recorded call elapsed time. This is conservative client pacing, not a guarantee of account-wide capacity.

The runner requires serial execution for this policy and waits one quota window between Google-consuming trials. The shared 40-request task ceiling bounds A plus Best to 400 logical Google dispatches across the five IDs; SDK/network accounting and unrelated account use are outside that bound. NVIDIA requests do not consume the Google quota. Dashboard evidence supplied by the user showed Flash-Lite 500 daily requests, 15 RPM and 250,000 TPM.

## Baselines and accounting

A selects the highest policy tier; B selects the lowest. The baseline observer verifies physical identity, meters requests through a one-model threshold ledger, and preserves Pi messages. Baseline effort comes from Pi's default ctx.thinkingLevel, without a launcher override; it is not necessarily the policy tier's low/off effort. It does not install Best's routing/file/shell guards or native handoff rewriting. The shared launcher disables automatic compaction and hidden provider retries. Pi native work retries are enabled for at most two consecutive retries after an error, with the retry counter resetting after a successful response, starting with two-second exponential backoff and a 30-second maximum agent delay. Each attempt is rerouted and logged, and stays in one task ledger. Error attempts do not advance step-down cooldown; unknown usage retains a conservative cost reservation. A final error is closed on session shutdown, or before a fresh user input. Summary retries remain limited to completed, metered truncation. Baselines retain ledger budget/request admission; they are pinned-model harness baselines, not unrestricted default Pi.

Every journal record identifies configuration; Harbor metadata identifies configuration and observer_loaded or plugin_loaded. Usage distinguishes reported tokens, normalized Pi bucket costs and provider-only total provenance. All actual calls, including summaries, count in cost/latency figures. Provider/model switches and effort changes are counted separately.

With --pricing, reported token buckets are multiplied by configured effective rates per million; list-rate computations are separate. Zero effective rates require the explicit versioned profile. These costs are computed at configured effective rates, billing not independently audited; they are never labeled provider-reported. Without pricing, unknown actual spend/buckets remain completeness gaps.

pinnedACounterfactualUsd is a cold-cache list estimate on observed routed work-token counts, using the highest tier supplied to that ledger at each work dispatch. It excludes summaries. Different tokenizers, prompts and behavior prevent treating it as measured baseline A or measured savings.

Admission precedes quota acquisition. A cancelled or rejected quota wait can consume a slot and emit usage_missing even when no physical request was sent. Forty slots remain an upper bound on physical requests, not proof that every slot was dispatched. The native summary's shared 90-second deadline includes quota waiting, so pacing can exhaust it before generation completes. Baseline B supplies only its economy model to its observer ledger: its generic pinned-A field is not an A-model counterfactual.

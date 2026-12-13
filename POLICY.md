# Routing policy

The executable source is [routed/policy.json](routed/policy.json), version 1.5.0, together with [core.mjs](routed/core.mjs), [task.mjs](routed/task.mjs), [pi.mjs](routed/pi.mjs), and [paths.mjs](routed/paths.mjs). These rules describe Best; A/B differences are explicit below.

| Tier | Physical provider / model | Requested effort | Latency forecast |
|---|---|---|---|
| economy (0) | nvidia / nvidia/nemotron-3.5-lightning-30b-a3b | off | 3 seconds |
| review (1) | google / gemini-3.8-flash | low | 9 seconds |

A model is available only when Pi supplies the physical registry entry, positive integer output limit, four finite nonnegative catalog rates, and configured authentication. Unavailable models are excluded; there is no silent replacement provider.

## Floors, tools and recovery

Best enables read, edit, write and bash. File guards resolve paths inside the real workspace and reject unrecognized file tools, ambiguous characters, traversal, recognized credential components, symlinks, hard-linked files and nonregular targets. Write may create missing targets after checking existing ancestors; edit/read require existing files. Sensitive component words are exactly auth, oauth, iam, authentication, authorization, security, permissions, billing, migrations and payments.

Sensitive access requires review. An economy attempt is blocked before execution and makes the process's sensitive floor persistent. A sensitive path in a file-scoped spec raises the floor before its first request. All bash requires review and is denied in file-scoped subtasks. An economy bash attempt requests review for the next call; a successful assistant response at review clears this transient shell requirement. User-bash is disabled in Best.

Two finalized tool errors or three successful writes/edits to the same canonical path raise the floor. A standalone rg/grep command returning 1 is a search miss when its command contains none of the checked shell-composition characters; other failed commands count as errors. Two consecutive nonempty, error-free batches without edits clear tool-error and repeated-edit pressure. No-tool batches do not clear it. Recovery never removes the sensitive floor. A manual pin below the floor blocks admission.

Automatic step-down is disallowed until three completed work calls on the same physical provider/model. A model change starts that work-call count again. Summary calls do not advance it. A manual pin bypasses this cooling rule, but not budget, availability or the work floor.

## Admission, cache and engines

Each task has a USD 2 admission budget and at most 80 dispatched requests, including handoff summaries. Each transcript message is hashed; its serialized UTF-8 byte length is the size proxy. Input estimation adds an 8,192-token allowance and reserves the model's maximum output. A cold reservation prices all estimated input at the highest input/cache-write/cache-read catalog rate. Dispatch requires charged cost plus that reservation to fit the budget. Reservations use SDK catalog rates, independently of the reporting pricing profile.

Cache credit requires identical provider/model/requested effort, matching leading message hashes, age below 240 seconds and a minimum 1,024 reused tokens. Credit is capped by observed cache-read plus cache-write tokens. The warm estimate prices remaining input at max(input, cache-write), reused input at cache-read, and output at the output rate. Admission still uses the cold reservation. Successful, matched and measured responses reporting cache activity can establish a cache estimate; compaction clears it.

Eligible routes satisfy the work floor, cooling rule and optional pin. Among budget-admitted candidates, the 12-second forecast target excludes slower candidates when any timely candidate exists. Otherwise slower routes remain allowed and log target-exceeded. This is a preference, not a runtime deadline.

Threshold chooses the lowest eligible tier. Cache-aware chooses the least estimated next-call cost, retaining the previous eligible tier when the saving is below USD 0.002. Advice includes a reason and confidence 0.5, explicitly uncalibrated. Missing/out-of-range confidence or a tier outside the candidate pool blocks dispatch.

One call may be pending at a time. Completion reconciles the reservation against measured Pi cost; unknown accounting charges at least the reservation. A mismatched assistant provider/model closes dispatch. Budget figures are admission accounting, not audited billing.

## Native provider handoff

After a completed tool turn, Best previews the next work route. A physical provider/model change triggers Pi's native generateSummaryWithUsage helper on the previous physical model. The helper receives the projected context including pending turn entries. Its no-tools call is logged as decision.purpose=handoff-summary, initially capped at 8,192 output tokens, clamped to the physical model limit, with one shared 90-second deadline, and consumes normal budget/request allowance.

A completed, metered summary ending at its token cap may retry once at up to 16,384 tokens, clamped to the physical limit. Both attempts regenerate the original context and are separately reserved and settled. There are at most two attempts, and only a complete summary can become a compaction. Provider errors, unknown usage, thrown streams, cancellation and budget rejection do not qualify for this retry. Caller cancellation is combined with the shared deadline.

Only this summary purpose may use a previous-model pin below the current work floor: it must match the previous tier and have exactly that one model available. It cannot run tools. The turn_end handler returns a native compaction entry with firstKeptEntryId=null and continues the task. Before subsequent virtual dispatch, the session branch is scanned for committed compactions; IDs deduplicate cache invalidation. A session_compact hook also handles delivered compaction events. Summary failure emits task_error, records failure and stops further handoff dispatch. Ordinary manual/model-driven compaction is cancelled in Best; automatic compaction remains disabled.

## Baselines and accounting

A selects the highest policy tier; B selects the lowest. The baseline observer verifies physical identity, meters requests through a one-model threshold ledger, and preserves Pi messages. It does not install Best's routing/file/shell guards or native handoff rewriting. The shared launcher disables automatic compaction and retries. Baselines retain ledger budget/request admission; they are pinned-model harness baselines, not unrestricted default Pi.

Every journal record identifies configuration; Harbor metadata identifies configuration and observer_loaded or plugin_loaded. Usage distinguishes reported tokens, normalized Pi bucket costs and provider-only total provenance. All actual calls, including summaries, count in cost/latency figures. Provider/model switches and effort changes are counted separately.

With --pricing, reported token buckets are multiplied by configured effective rates per million; list-rate computations are separate. Zero effective rates require the explicit versioned profile. These costs are computed at configured effective rates, billing not independently audited; they are never labeled provider-reported. Without pricing, unknown actual spend/buckets remain completeness gaps.

pinnedACounterfactualUsd is a cold-cache list estimate on observed routed work-token counts, using the highest available tier at each work dispatch. It excludes summaries. Different tokenizers, prompts and behavior prevent treating it as measured baseline A or measured savings.

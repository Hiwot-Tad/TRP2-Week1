# Final evaluation completed

All 15 policy 1.7.2 trials finished; no benchmark process needs to remain running. Final verifier passes A 2/5, B 1/5, Best 0/5. Root runs/ and traces/ preserve every planned first trial. Source freeze e378a6e. Unknown usage, receipt reconciliation differences, two baseline timeout journals, summary overhead and quota constraints are disclosed. Recommendation: do not deploy. No paid access or additional benchmark run is needed. Credentials remain external.

Historical checkpoints below are superseded.

# ACTIVE final evaluation ? latest checkpoint

Policy1.7.2 source freeze e378a6e. Controller is RUNNING under run tag week1-final-v172, serial, official snapshot jobs/task-cache/week1-final-r2. Do not launch duplicate controllers or change routed/adapter during it. Source hash1bb014d35294... recorded in jobs/runner-configs/week1-final-v172/plan.json. Keys remain outside repo at C:/Users/Hp/.config/trp2/runtime.env. Pi only inside Docker. Preserve unrelated interim changes and code-db/code-redis containers.

This supersedes the rate-limit pause below: user supplied Flash-Lite quota500RPD/15RPM/250kTPM. Final pool NVIDIA Nemotron3.5Lightning and Google gemini-3.5-flash-lite. Policy40requests/task bounds Google A+Best at400dispatches; process-local14/65s and240kinput/65s pacing, serial cross-trial65s cooldown. Native Pi work retries2, separate physicalattempt records, one ledger (real offline SDK probe passed). Summary modelreviewtier1, native text serialization,8192?16384 lengthretry, shared90sdeadline. Both stay/switch estimates now logged on summary switches. Error attempts do not advance cooldown; unknown usage makes pinned-A counterfactual null.

First15matrix policy1.4.1 archived evaluations/frozen-v1 with exact source: A0/5 B1/5 Best0/5; Bfusesocpassedtests despite timeout. Another policy1.7.0 BestHermes preflight ended503; controller was stopped and thattrial preserved evaluations/preflight-v170. No earlierfailures are discarded. Current1.7.2 frozen before all15newoutcomes. No heldout instructions/solutions read to tune repairs.

Tests46Node(primary explicit filenames) and61Python pass. Currentpool Docker smoke4calls1switch1cache resetanswer42passed. Offline realPi retryprobe2attempts1ledger1receiptunknownerrorusagepassed. Adapter0.1.3 nowcapturesjournals infinally andpreservesoriginalexceptions, nulltotalsforpartial/unknown.

Next: monitor jobs/runner-configs/week1-final-v172/attempts.json and per-trialresults; wait all15. Controller manifest excludesexceptions, so use scripts/inventory-attempts.py onplan to buildcountedmanifest includingallfirsttrials. Export with scripts/export-runs.py --allow-incomplete-evidence --write to ROOT runs/traces (currentlyabsent). Buildportable runs/manifest.json. scripts/report-evaluation.py generates RESULTS/accounting evenwithhonestnullgaps; scripts/audit-usage.py providesknown-response subsetindependently; audit-estimates.py quantifiesestimates. Preserve allverifier outcomes includingreward1withexception. Do notrerunforbetter score.

Then finalize PREDICTIONS outcome correspondence and Brier withouteditingPRED (scripts/score-predictions.py), FAILURES/CLAIMS/KNOWN_GAPS/MEMO. Verifyexporthashes, scansecrets, freshclonetests, commit/push. Archivepricing forfirsteval is evaluations/frozen-v1/pricing.json. .gitattributes disablesevidencebyteconversion. Source anddocs readybutrootRESULTS currentlypending. Latest pushedmain may aada072; currentlocal e378a6e notyetpushed. Noautogradesubmission or paidaccessauthorized.

--- Historical handoff ---

# Latest continuation checkpoint ? 13 December 2026

User reports reaching a rate limit. New inference has been paused. A question is pending: Codex/ChatGPT usage, Google quota, or NVIDIA/OpenRouter? Also pending: project RPD limit for gemini-3.5-flash-lite. Do not start more calls until the user clarifies. Never request key values in chat.

Project C:/Users/Hp/TRP2-Week1. External credentials C:/Users/Hp/.config/trp2/runtime.env. Pi only inside containers. Preserve unrelated interim modifications. Do not restart Docker or disturb code-db/code-redis. All benchmark controllers and probes have finished; do not launch duplicate jobs.

Completed: first full 15-pair matrix week1-recovery-20261213-r2, frozen policy1.4.1. Verifier passes A0/5,B1/5,Best0/5. B fusesoc passed tests despite a 1,800s execution timeout. B copier and fusesoc journals were recovered as incomplete prefixes (53/37 calls); original result metadata unchanged. Full sanitized evidence, portable manifest, reports, logs and exact old source are committed under evaluations/frozen-v1/. Original plugin SHA9c9c7b5ba94eddd582fbf2a0e8305df2f780d2ceb17a476d610ce9c0041ee32b matches archive. .gitattributes preserves evidence bytes to protect hashes.

Current main includes repair commit11ae79e (policy1.5.0), cherry-picked from isolated branch repair/native-summary-caps commit81e2c14. Changes ONLY pi.mjs/policy.json/router tests: start summaries8,192, retry one metered length result at16,384, clampphysicalmax, shared90s deadline, preservecaller cancellation, no provider retries. Explicit primary Node test files pass30tests; Python accounting passes50. Use explicit Node filenames, otherwise Node discovers duplicate tests in jobs/summary-repair.

Live synthetic smoke jobs/summary-smoke-v150-1 completed NVIDIA summary (2,910outputtokens), committed cache reset, attemptedGoogle then failed429. Quota error explicitly says GenerateRequestsPerDayPerProjectPerModel-FreeTier quotaValue20 for gemini-3.8-flash. This is a daily quota, not just temporary503. Smoke evidence copied under evidence/summary-repair-smoke-v150.*. No new held-out evaluation after repair yet. Current executable pool still NVIDIA + Gemini3.8Flash.

Alternative probe succeeded: gemini-3.5-flash-lite two same-model SDK calls toolUse?stop, answer14, reasoning low. evidence/google-flash-lite-roundtrip.json; script scripts/google-roundtrip.mjs. Catalog input0.30/output2.50/cacheRead0.03/cacheWrite0; paid-Nemotron equivalent0.05/0.16 gives6x/15.625x list gap. Google billing not independently audited. Quota notverified; user asked for RPD on AIStudio. Official docs https://aistudio.google.com/docs/pricing and /docs/rate-limits confirm model-specific/project quotas; exact active quota is dashboard-specific. No pool change yet.

Next after clarification: verify FlashLite free quota; select it only if viable, update policy/pricing/docs version1.6 and test a non-heldout end-to-end routing smoke. Preserve first evaluation and predictions unchanged. Any revised evaluation must be clearly labelled post-result engineering repair/newpool, not pristine heldout tuning. If model pool changes, A must be reevaluated. Do not replace legitimate old failures silently; archive all attempts. Consider adapter finally-download/graceful deadline so future timeouts preserve journals. Do not implement unmetered retries or bypass floors. No paid API authorization.

Still needed: current root RESULTS/CLAIMS/MEMO/FAILURES/KNOWN_GAPS consistency; root runs/traces for counted final revision; honest forecast outcomes+Brier (scripts/score-predictions.py), estimate audit, independent token audit, secret scan, final tests/fresh clone, commit/push. PREDICTIONS/HELDOUT unchanged; no backdating. GitHub is publicly fetchable without credentials. Latest remote may still9e03ead; push checked local progress after secret scan.

Historical checkpoint below is superseded.

---

# Current project status and continuation

## Current recovery session: 13 December 2026

The active full matrix uses run tag `week1-recovery-20261213-r2`, original snapshots from `jobs/task-cache/week1-final-r2`, parallelism 2. Do not launch duplicate controllers. Look at `jobs/runner-configs/week1-recovery-20261213-r2/attempts.json` and per-trial results; the controller manifest excludes exceptions and is not by itself a complete evaluation inventory.

Original routing source and policy 1.4.1 remain frozen at commit 3ae991b. Adapter-only recovery commits fix Harbor dependency names and permit a checksum-verified archive of identical Pi 1.10.0/Node24.24.0. Runtime package metadata is committed; binary archive stays ignored. No held-out-informed routing changes are made.

Known measured results: B ytmusicapi verifier0, no execution exception,71calls. Best Hermes verifier0, plugin summary cap exhausted after2meteredcalls. A Hermes verifier0, Google503 after successful calls, unknown usage on failed call. Retain all these results, including costs; do not rerun to replace legitimate failures. Google failures and unknown usage must stay explicit.

Tests:21 router and42 accounting tests pass. A helper agent is enhancing evidence export to retain measured plugin failures and explicitly incomplete provider-failure snapshots; no router edits. `scripts/check-secrets.py --env-file <external runtime.env>` scans tracked files and exports without printing secrets; first audit109files,0matches.

Next: let remaining jobs finish; inventory all15pairs (include failed attempts); export sanitized runs/traces with verifier outcomes; compute RESULTS and costs only from measured usage; update FAILURES/CLAIMS/KNOWN_GAPS/MEMO; scan credentials; commit and push. No actual-billing or performance superiority claims without evidence. The deadline has passed; do not backdate commits or predictions.

Historical handoff below remains for provenance; its live status is superseded by this section.

---

# Claude handoff: TRP2 Week 1 Routed Harness

Snapshot: 12 December 2026, about 22:04 Africa/Nairobi. The user reports about one hour left. Confirm the actual cutoff. Continue the existing original project; do not start over or copy the friend's submission.

## Locations and authorization

- Project: C:/Users/Hp/TRP2-Week1
- Repository: https://github.com/Hiwot-Tad/TRP2-Week1 (main)
- Latest pushed commit at handoff: 906e796.
- Plugin/prediction freeze: 3ae991b; runner-only Windows fix: d63bf10.
- External credentials: C:/Users/Hp/.config/trp2/keys.env; normalized execution file: C:/Users/Hp/.config/trp2/runtime.env. Use the runtime file via --env-file. Never print key values or include them in Git/chat.
- Harbor Python: C:/Users/Hp/.config/trp2/harbor-venv/Scripts/python.exe.
- Shell is PowerShell. Read/write project and execute Docker through local tools. Docker Desktop is already running. Do not restart it or disturb the user's code-db/code-redis containers.
- User authorized building, free-provider tests, all official benchmark runs, commits and pushes. Only original work and real evidence; no invented results.

## Immediate status: evaluation incomplete

The official 15-pair A/B/Best matrix has been launched, but there are ZERO verified completed solver runs at this snapshot. Two initial corrected-launch Hermes jobs failed during Docker image preparation. Do not call those task failures, passes, or completed benchmark evidence.

A controller is still running with run tag week1-final-r2 and parallelism 2. A separate docker pull of the official Hermes base image is also running. Check live processes before launching duplicate controllers. Codex tool session IDs were 1383 (controller) and 56376 (pull); Claude cannot necessarily attach these tool IDs, so inspect OS processes and files.

Read these first:
- jobs/runner-configs/week1-final-r2/attempts.json
- jobs/runner-configs/week1-final-r2/manifest.json (may be absent/incomplete)
- jobs/runner-configs/week1-final-r2/plan.json and per-job .log files
- jobs/week1-final-r2-*/ trial and result files

The runner's 'Completed N/15' means jobs ended; it does NOT establish successful solver execution. Check exception_info and verifier_result.

## Remaining blocker

Initial week1-final launch had Windows console Unicode errors and simultaneous registry extraction conflicts. Those were fixed in the controller using UTF-8 and serial package export, with all failed logs retained. Local packages are under jobs/task-cache/week1-final-r2/.

The corrected first two Hermes builds then failed after about 10 minutes: 'failed to copy: httpReadSeeker: failed open: no active sessions'. A direct pull was started to populate the base image outside BuildKit:

docker pull swerebench/sweb.eval.x86_64.nesquena_1776_hermes-webui-330_interface:latest

Old failed-controller Docker build clients were stopped by verified PID; leave current jobs alone unless diagnosis requires intervention. Inspect Docker buildx history/logs and the active pull. Infrastructure failures can be rerun with a documented new run tag; retain all attempts. Never rerun merely to replace a legitimate reward-0 result. Do not tune on held-out tasks.

## Implemented and verified

- Pi 1.10.0, Harbor 0.28.0, installer Node 24.24.0. Pi always runs inside containers.
- Policy 1.4.1; threshold and cache-aware deterministic engines; sensitive floors; failed-tool/repeated-edit signals; cooldown; estimates; /route and pin command; fresh-context CLI subtask specs; JSONL accounting and receipts.
- Current pool: provider nvidia, model nvidia/nemotron-3.5-lightning-30b-a3b; provider google, model gemini-3.8-flash. Required keys NVIDIA_API_KEY and GEMINI_API_KEY. Old OpenRouter key remains saved but current runner does not require it.
- NVIDIA key authenticated HTTP 200, exact model catalog entry found. NVIDIA Pi SDK two-call tool round trip passed with answer 14: evidence/nvidia-pi-roundtrip-confirmation.json. Requested effort off still reported reasoning tokens; do not claim it suppresses all reasoning.
- Historical OpenRouter/Google native handoff smoke passed six calls, two model switches, two native compactions/cache resets and answer.json={answer:4}. Current NVIDIA/Google full handoff is not yet proven by an official solver run.
- Gemini rejects foreign tool-call history without thought signatures. The plugin uses Pi native turn_end compaction drafts (firstKeptEntryId:null) and Pi's generateSummaryWithUsage, not provider payload rewriting. Summary calls are separately metered. Cache reset is detected by scanning committed session entries before dispatch.
- 21 Node router/accounting tests and 35 Python accounting tests passed before evaluation. B baseline greeting passed on the earlier OpenRouter route; A greeting encountered a Google 503. No complete A/B/Best claim.
- Documentation exists: README, POLICY, DESIGN, KNOWN_GAPS, CLAIMS, FAILURES, MEMO, RESULTS, PREDICTIONS, pricing.json. RESULTS and MEMO explicitly say evaluation incomplete.

## Required completion

1. Resolve task image startup, then let/run A, B and Best on every ID in unchanged HELDOUT.md. Keep the frozen plugin unchanged; disclose any necessary infrastructure changes. PREDICTIONS.md is committed before held-out evaluation; DO NOT edit it.
2. Preserve all real trial outputs and all failure attempts. Export validated evidence and join Best decision/usage records with actual verifier outcome.
3. Use scripts/export-runs.py (dry-run default, explicit --write requires all 15) and scripts/summarize-results.py with pricing.json. Read their help/source. No table can be labelled complete until every pair is present.
4. Update RESULTS, FAILURES, CLAIMS, KNOWN_GAPS and MEMO from actual files; calculate Brier score only from a complete qualifying outcome inventory. The original probability values were retained, and missing pre-Wednesday commit proof is disclosed.
5. Audit secrets, commit/push evidence and report the exact final commit. Current GitHub snapshot is a documented incomplete implementation, not a completed assignment.

Useful commands, from project root:

node --experimental-test-isolation=none --test
python -B -m unittest discover -s tests -p test_results.py
python scripts/audit-secrets.py --keys-file C:/Users/Hp/.config/trp2/runtime.env

Runner (DO NOT duplicate if existing controller is alive):
& 'C:/Users/Hp/.config/trp2/harbor-venv/Scripts/python.exe' -X utf8 scripts/run-harbor.py --configuration All --env-file C:/Users/Hp/.config/trp2/runtime.env --run-tag NEW-UNIQUE-TAG --parallel 2 --execute

Accounting, when all evidence is complete:
python scripts/summarize-results.py PATH-TO-MANIFEST --pricing pricing.json --json-output summary.json --markdown RESULTS.md

Configured effective prices are zero for the free NVIDIA route and user-declared Google free tier. They are NOT independently audited bills. Keep SDK/catalog totals, provider-reported totals and computed configured costs distinct. The 3x comparison uses the paid OpenRouter equivalent of Nemotron (0.05 input/0.16 output per million) against Google's 0.75/3.75 list rates. Do not claim monetary savings at actual zero prices.

Other existing uncommitted changes under interim/ predate this final work. Do not delete or reset them. Raw jobs are ignored by Git, so a GitHub clone alone does not contain the local run state. Give Claude access to this local folder and terminal/Docker tools.

## Latest savepoint update

A machine-readable live snapshot is saved in evidence/handoff-latest-status.json. Read it together with the current runner attempts/manifest files: background jobs may have advanced after this snapshot. The preceding handoff was committed as 055c83b, but that push failed because github.com could not be resolved. The next local savepoint was b200ccd; the last confirmed remote main was 906e796. A later push may advance it: check git log -1 and git rev-parse origin/main before assuming GitHub contains this handoff. The source remains frozen; no routing changes were made after official launch. Do not duplicate the active controller. Existing uncommitted interim files are preserved locally and were not reset or folded into the final implementation commit. All remaining source, documentation and current handoff files have been saved locally.

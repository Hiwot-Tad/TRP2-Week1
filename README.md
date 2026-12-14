# TRP2 Routed Harness

Pi 1.10.0 (`@earendil-works/pi-coding-agent`) / Harbor 0.28.0 harness with a pinned baseline observer, per-request routing, metered native provider handoffs, and evidence accounting. The installer pins Node 24.24.0; the standalone Dockerfile uses the Node 24 image line. The Harbor adapter is 0.1.3.

Policy [1.7.2](routed/policy.json) uses direct NVIDIA `nvidia/nemotron-3.5-lightning-30b-a3b` for economy and Google `gemini-3.5-flash-lite` for review. A pins Google, B pins NVIDIA, and Best routes between them. Live calls require `GEMINI_API_KEY` and/or `NVIDIA_API_KEY` in an external environment file. Historical OpenRouter probes do not establish current NVIDIA switching behavior.

## Run and validate

Install the pinned Harbor host dependency with `python -m pip install harbor==0.28.0`. Docker must be running. The plugin and pinned Pi are installed into the container by `docker build -t trp2-routed:0.1.0 .`; Pi is never run on the host.

From the repository root, use the Python environment containing Harbor 0.28.0:

```powershell
$trp2Python = 'C:/Users/Hp/.config/trp2/harbor-venv/Scripts/python.exe'
& $trp2Python scripts/run-harbor.py --configuration All --env-file C:/Users/Hp/.config/trp2/runtime.env
```

The command prepares configurations without inference. Add `--execute` to run the official five IDs in [HELDOUT.md](HELDOUT.md), once per A/B/Best configuration. All schedules Best, A, B for each task; default `--parallel 1` is serial. Explicit `--parallel 2` shares provider quotas and can increase throttling. `--smoke` substitutes only the synthetic file-roundtrip task.

Before benchmark execution, the runner requires committed, unchanged HELDOUT/PREDICTIONS and clean routed source, adapter and Dockerfile. It records the source commit/hash and prediction hash. Jobs, plan, attempts and the evolving trial manifest are under `jobs/runner-configs/<run-tag>/`. An incomplete manifest is not final evidence. Reusing a run tag can reuse an existing trial result; review attempts rather than treating it as a fresh run.

After all evidence is available:

```powershell
& $trp2Python scripts/summarize-results.py jobs/runner-configs/<run-tag>/manifest.json --pricing pricing.json --validate-only
```

Use `--json-output summary.json` to save figures; explicit `--markdown RESULTS.md` writes Markdown only when complete. Configured effective costs use reported tokens and the public, versioned pricing profile: billing is not independently audited. Provider-reported and SDK catalog amounts remain separate observations.

## Local development

```powershell
node --experimental-test-isolation=none --test tests/receipts.test.mjs tests/router.test.mjs tests/rate-limit.test.mjs tests/summary-policy.test.mjs
python -B -m unittest discover -s tests -p 'test_*.py'
docker build -t trp2-routed:0.1.0 .
```

The launcher accepts `interactive`, `prompt <text>`, or `subtask <json-file>`. Best supports `/route`, `/route auto`, and `/route off [economy|review]`; pins still obey admission and floors. `TRP2_ENGINE` selects cache-aware or threshold; `TRP2_CONFIGURATION` selects A/B/Best. Subtasks require Best and a spec containing objective, acceptance and 1–12 explicit file paths, at most 4 KiB; each has a fresh process and budget.

## Final outcome

All 15 final attempts are committed under runs/ and traces/: A passed 2/5, B 1/5 and Best 0/5. Do not deploy this router based on these runs. Complete cost/cache totals are unknown because of provider errors and two incomplete baseline timeout journals. See [RESULTS.md](RESULTS.md), [FAILURES.md](FAILURES.md), [known-response subset](evidence/final-observations.md), and [KNOWN_GAPS.md](KNOWN_GAPS.md).

Reproduce the final table without API calls:

```powershell
python scripts/report-evaluation.py runs/manifest.json --json-output jobs/recomputed-accounting.json --markdown jobs/recomputed-results.md
python scripts/score-predictions.py evidence/failure-outcomes.json --output jobs/recomputed-brier.json
```

The report deliberately retains unknown values and validation errors. These commands reproduce the incomplete accounting; they do not certify complete measurements. The observational Brier score is 0.1008333333, with timing and exposure limitations disclosed in the score file.

## Verification status

The complete first 15-pair evaluation is preserved under [evaluations/frozen-v1](evaluations/frozen-v1/README.md): A 0/5, B 1/5, Best 0/5. The B fusesoc test pass occurred despite an execution timeout. Two B timeouts have recovered incomplete journal prefixes; unknown whole-run totals are not filled with zero. Google 503s and the original 2,048-token summary cap stopped other trials.

Current policy 1.7.2 is a disclosed post-evaluation repair and model-pool revision. It uses native review-model summaries, bounded summary retries, 40 requests per task and serial quota-aware scheduling. Google Flash-Lite passed its own two-call SDK tool round trip. The user supplied its 500-RPD, 15-RPM and 250k-TPM limits. The current-pool routing smoke passed with four metered calls, one model switch, one cache reset and the expected answer file. All 46 router/quota tests and 63 Python accounting/adapter tests passed. Pinned versions remain Pi 1.10.0 and Harbor 0.28.0; adapter 0.1.3 preserves journals on execution exceptions.

The complete first evaluation is retained under evaluations/frozen-v1, including exact original plugin bytes matching Harbor's recorded hash. No earlier failure is replaced or relabelled. Any revised results are identified by their new source version. The quota policy requires --parallel 1; extra keys do not add project quota. After building the Docker image, `python scripts/prepare-runtime.py` prepares the optional local runtime archive.

See [POLICY.md](POLICY.md), [DESIGN.md](DESIGN.md), and [KNOWN_GAPS.md](KNOWN_GAPS.md) for behavior and limits.

## Contributions and upstream credit

Original project code is in `routed/`, `trp2_harbor.py`, `scripts/` and `tests/`. This includes the two deterministic engines, floor enforcement, cache estimates, ledger, native-handoff integration, baseline observer, run controller and evidence validators. No code or run results were copied from the reference submission.

The implementation imports and invokes Pi's published SDK and native summary helper; those upstream implementations are not claimed as original work. Pi is maintained at https://github.com/earendil-works/pi. Harbor provides isolated benchmark execution and verification (https://github.com/laude-institute/harbor). Official SWE-rebench task packages and tests are external benchmark material, not authored here. The pinned installer manifests retain upstream dependency/license metadata. No third-party router was forked.

For a portable host command once Harbor is installed, run `python scripts/run-harbor.py --configuration All --env-file <absolute-external-env-file> --execute --parallel 1`. The personal Windows Python path above is this machine's existing Harbor environment. To inspect progress without inference: `python scripts/evaluation-status.py --run-tag week1-final-v172`. To export all first outcomes after completion: `python scripts/finalize-evaluation.py --run-tag week1-final-v172 --write`, then review the report and run the credential audit before committing.

The Harbor adapter import path is `trp2_harbor:RoutedAgent`, version 0.1.3. Current regression evidence is 46 offline Linux Node tests and 63 Python accounting/adapter tests. Two accounting regressions were added after evaluation started; the runtime source remains unchanged from e378a6e.

For interview review after export, use `python scripts/explain-decision.py traces/<official-task-id>.jsonl --sequence <number>`. It reads saved estimates and outcomes without running a model. `scripts/wait-and-finalize.py --run-tag week1-final-v172` can wait and create local artifacts; it never publishes them and still requires a final evidence/credential review.

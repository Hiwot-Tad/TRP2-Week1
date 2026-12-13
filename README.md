# TRP2 Routed Harness

Pi 1.10.0 / Harbor 0.28.0 harness with a pinned baseline observer, per-request routing, metered native provider handoffs, and evidence accounting. The installer pins Node 24.24.0; the standalone Dockerfile uses the Node 24 image line. The Harbor adapter is 0.1.2.

Policy [1.4.1](routed/policy.json) uses direct NVIDIA `nvidia/nemotron-3.5-lightning-30b-a3b` for economy and Google `gemini-3.8-flash` for review. A pins Google, B pins NVIDIA, and Best routes between them. Live calls require `GEMINI_API_KEY` and/or `NVIDIA_API_KEY` in an external environment file. Historical OpenRouter probes do not establish current NVIDIA switching behavior.

## Run and validate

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
node --experimental-test-isolation=none --test
python -B -m unittest discover -s tests -p test_results.py
docker build -t trp2-routed:0.1.0 .
```

The launcher accepts `interactive`, `prompt <text>`, or `subtask <json-file>`. Best supports `/route`, `/route auto`, and `/route off [economy|review]`; pins still obey admission and floors. `TRP2_ENGINE` selects cache-aware or threshold; `TRP2_CONFIGURATION` selects A/B/Best. Subtasks require Best and a spec containing objective, acceptance and 1–12 explicit file paths, at most 4 KiB; each has a fresh process and budget.

## Verification status

Updated 13 December 2026. The recovery matrix `week1-recovery-20261213-r2` is running against the original official task snapshots. One valid B ytmusicapi trial completed with reward 0 and 71 calls. Best's first Hermes trial failed after a metered native summary reached its 2,048-token cap; this is a plugin failure, retained rather than rerun for a better result. The final comparison is pending.

All 21 router tests and 42 evidence-accounting tests pass. These tests do not establish task success. The current plugin hash matches the pre-evaluation freeze. Adapter 0.1.2 can upload a checksum-verified archive of the same Pi/Node runtime to reduce network installation delays. To prepare that optional local archive after building the image:

```powershell
python scripts/prepare-runtime.py
```

The archive stays under ignored `jobs/runtime/`, contains no plugin or host credentials, and is not a substitute for the committed source installer. Installation method affects setup walltime; agent execution and full trial time are reported separately. Use `--task-cache jobs/task-cache/week1-final-r2` only to reuse the original downloaded five-task snapshot.

See [POLICY.md](POLICY.md), [DESIGN.md](DESIGN.md), and [KNOWN_GAPS.md](KNOWN_GAPS.md) for exact behavior and limits.

## Contributions and upstream credit

Original project code is in `routed/`, `trp2_harbor.py`, `scripts/` and `tests/`. This includes the two deterministic engines, floor enforcement, cache estimates, ledger, native-handoff integration, baseline observer, run controller and evidence validators. No code or run results were copied from the reference submission.

The implementation imports and invokes Pi's published SDK and native summary helper; those upstream implementations are not claimed as original work. Pi is maintained at https://github.com/earendil-works/pi. Harbor provides isolated benchmark execution and verification (https://github.com/laude-institute/harbor). Official SWE-rebench task packages and tests are external benchmark material, not authored here. The pinned installer manifests retain upstream dependency/license metadata. No third-party router was forked.

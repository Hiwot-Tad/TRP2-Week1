# Harbor integration check ? 12 December 2026

Harbor 0.28.0 loaded the original TRP2 plugin in Pi 1.10.0 and passed a synthetic file round-trip task. This is infrastructure evidence, not SWE-rebench performance. No held-out task was used.

The passing task requested exactly five characters, `hello`, in a file. Its verifier awarded 1, and the collected artifact is hex `68656c6c6f`. Harbor metadata records `plugin_loaded: true` and the loaded source SHA-256. The receipt contains three completed Nemotron calls, zero unknown-usage calls and provider-reported actual cost USD 0. No cached tokens were reported.

## Earlier checks retained

- `trp2-smoke`: newline task, reward 0, no execution exception. The output file was not collected on this attempt.
- `trp2-smoke-diagnostic`: the same task encountered a provider HTTP 502; it is not counted as a model task success. This exposed that Harbor's convenience execution helper raised before receipt export.
- `trp2-smoke-diagnostic-2`: direct environment execution preserved receipts. The task again scored 0; the artifact contains five characters with no newline, despite the model claiming it met the newline instruction. The verifier correctly rejected it.
- `trp2-smoke-file-roundtrip`: a separate task explicitly requiring no newline passed, reward 1. Its result does not replace the failed newline tasks.

Results, receipts, verifier output and available artifacts for all four attempts are under `evidence/harbor-smoke/`. `summary.json` is generated from the actual trial result files. Raw jobs remain locally under the ignored `jobs/` directory.

This does not prove switch behavior, cache savings, test execution, compaction, installation into standard SWE-rebench images or success on held-out tasks. Those remain separate checks.

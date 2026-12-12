# To Copperline's VP of Engineering

**Recommendation: do not deploy the router yet. Complete and audit the held-out comparison first.**

The current plugin routes Pi calls between direct NVIDIA Nemotron 3.5 Lightning and Google Gemini 3.8 Flash. Two deterministic engines advise a separate policy. Engineers can inspect `/route`, see decision records and receipts, and use `/route off review` to pin the review model while retaining policy floors.

The official evaluation requires A, B and Best on all five shared tasks. Those outcomes are pending. There is no supported statement yet about money saved, accuracy lost, or task time improved. A/B/Best costs will be calculated from reported token usage and the configured effective rates in pricing.json. Both routes are configured as free access; Google's account tier is user-declared and billing has not been independently audited. List-price comparisons remain separate from configured free-tier costs.

Development evidence supports a narrower claim. An older plugin passed a synthetic Harbor file round trip. A historical OpenRouter/Google switching check completed six calls, including two metered native summaries and two cache resets, and produced the expected answer file. The final NVIDIA route separately passed a two-call SDK tool round trip with answer 14. These checks do not replace the current-pool benchmark.

The main failure was Gemini rejecting tool history from another model because it lacked a thinking signature. The plugin now uses Pi's native boundary compaction before provider changes, preserving a summary instead of rewriting provider payloads. That loses verbatim history and adds measurable latency and tokens. The final policy also caps summaries and requires three work calls before stepping down. Its cold-cache pinned-A receipt figure is a labelled approximation using routed prompts, not an observed A run.

The weakest evidence is evaluation coverage. Free-provider 503s, Windows runner failures and uncalibrated cache estimates remain disclosed risks. The original forecast probabilities are retained; their final pre-held-out commit does not prove an earlier Wednesday freeze. Brier scoring remains pending the complete run inventory.

Reconsider deployment only after RESULTS.md reconciles to all 15 trial files and the recommendation accounts for every case where Best performs worse than A.

Evidence: [claims](CLAIMS.md), [failures](FAILURES.md), [known gaps](KNOWN_GAPS.md), [switch journal](evidence/shell-native-handoff-smoke-2.jsonl), [NVIDIA confirmation](evidence/nvidia-pi-roundtrip-confirmation.json).

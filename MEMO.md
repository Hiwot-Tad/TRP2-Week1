# To Copperline's VP of Engineering

**Recommendation: do not deploy this router. The tested setup is not reliable enough to establish a cost or accuracy benefit.**

The plugin routes Pi calls between direct NVIDIA Nemotron and Google Gemini. Two deterministic engines advise a separate, versioned policy; the policy enforces sensitive-work floors, a catalog-based budget and escalation rules. Engineers can inspect `/route`, review decision records and receipts, and use `/route off review` to pin the review model. Pinning does not remedy a provider outage.

The held-out evaluation retains every planned A, B and Best trial, including failed tasks. RESULTS.md and runs/ contain the measured outcomes and timing. On the five tasks, A passed two, B passed one and Best passed none. Best made 47 summary calls and 46 model switches, exhausting call allowances and encountering provider errors. Shorter runs caused by those failures are not faster delivery. The available results do not establish a general routing advantage or a reliable accuracy tradeoff.

Both accounts are configured for free access. Reported token usage is priced at the declared effective rates, with paid-list comparisons separate. This is not an audited bill, and failed provider responses can leave complete usage totals unknown. No cost-per-success claim is possible for a configuration with no passing tasks.

Native handoff preserves a summary rather than verbatim conversation and tool history. Summary inference adds cost and latency. Its expected overhead is not yet part of the engine's switch candidate, and maximum-output reservations are conservative bounds rather than calibrated forecasts. Additional Best tool guards also limit an isolated routing-effect interpretation.

Before deployment, repair and test summary completion and transient-failure handling on non-held-out tasks, align comparison controls, calibrate cache estimates and complete a fresh evaluation. Keep the present failures and frozen predictions. The current evidence supports withholding deployment, not a vendor-style savings claim.

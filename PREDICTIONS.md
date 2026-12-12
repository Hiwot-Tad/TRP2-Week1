# Week 1 interim predictions

Provisional forecasts for review before the Wednesday 20:00 UTC cutoff. Each probability estimates the chance of at least one qualifying occurrence during this week's tuning and held-out runs, assuming the proposed Copperline v0 is implemented and exercised in those runs. The plugin was unbuilt when these estimates were drafted. The reasons come from the design and synthetic incidents. There are no observed plugin runs behind the estimates.

| Incident | Probability | What would count and why |
| --- | ---: | --- |
| Refund review completed on an unexpected model | 0.30 | A protected review is dispatched below its required tier because the plugin reads an incompatible or missing policy field. The proposed task-risk engine and policy reader sit on every protected review path. The estimate reflects the opportunity for a mismatch during tuning, tempered by the planned policy validation and CI floor check. A wrong dashboard label with the correct actual model does not count. |
| Premium review route disappears from the provider catalog canary | 0.10 | During a provider route change, the plugin continues choosing an unavailable premium route long enough to fail a protected review. An upstream outage alone does not count. A route change must coincide with continued stale selection, and the proposed gateway has bounded retries and no silent model substitution. |
| Routing cost dashboard and provider totals disagree | 0.45 | A provider usage format mismatch makes the plugin or its metering adapter treat missing cache-read data as zero, and the resulting cost error affects a routing or budget decision. The proposed design combines two providers with different usage shapes, which gives this integration more opportunities to fail. The planned unknown-value handling would reduce the risk once implemented and tested. Dashboard-only discrepancies with no decision effect do not count. |

## Final pre-held-out freeze

The original probabilities above are retained unchanged: 0.30, 0.10 and 0.45. This commit is made before the first held-out solver run. It does not claim a Git timestamp before the earlier tuning probes or before Wednesday. The original draft had no committed timestamp proving that earlier cutoff.

The final economy route is direct NVIDIA Nemotron 3.5 Lightning; the review route is Google Gemini 3.8 Flash. Both keys are outside the repository. The tuning probes observed cross-provider thought-signature rejection, provider 503s, and an incorrect newline-completion claim. These observations are disclosed in FAILURES.md and are not retroactively called successful predictions.

The first forecast concerns an actual dispatch below the sensitive floor due to a policy-field mismatch; the current file guard and post-advice floor reduce that risk. The second requires stale selection during a route/catalog change; a provider outage alone does not count. The third requires a usage-format mismatch to produce a routing or budget error, not merely absent raw cache data or a labelled catalog estimate. The implementation records unknown cost provenance and conservative reservations.

For final scoring, match occurrences to these qualifying mechanisms, record both tuning and held-out evidence, and compute mean((probability - outcome)^2) only after the run inventory is complete. No final outcomes or Brier score are claimed at this freeze.

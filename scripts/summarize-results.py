#!/usr/bin/env python3
"""Validate local Harbor 0.28 evidence; never launch tasks or providers.

Manifest: {"official-task-id": {"A": "trial/path", "B": "...", "Best": "..."}}.
Paths are relative to the manifest. Exactly the five IDs in ../HELDOUT.md
and exactly A/B/Best are required. Duplicate JSON keys and reused evidence fail.
Configuration labels must match agent metadata. A/B require baseline observer
evidence and an explicit task_start.configuration; Best requires the router.

usage.normalizedCost contains Pi-calculated buckets, not provider actuals.
Optional future actual-bucket extension: costBucketsUsd = {input, cacheRead,
cacheWrite, output} plus costBucketsSource = "provider"; these explicit
provider-reported buckets must sum to the provider total. totalFromProvider
alone does not certify calculated buckets. No free-tier prices are inferred.
Optional pinnedACounterfactualUsd (legacy pinnedAUsd) is only an estimate.

Usage: python scripts/summarize-results.py manifest.json [--validate-only]
       [--pricing pricing.json] [--json-output summary.json] [--markdown report.md]
Pricing JSON: {"schema_version":1,"version":"public-version-label","models":{
  "provider/model": {"effectiveUsdPerMillion": {"input":0,"output":0,
  "cacheRead":0,"cacheWrite":0}, "listUsdPerMillion": {same four buckets},
  "effectiveBasis":"user-declared-free-tier" or "provider-free-route",
  "references":["https://public-pricing-reference"],"verifiedBilling":false}}}.
Configured costs are token bucket * rate / 1e6; billing is not audited.
JSON always goes to stdout, including validation gaps. Exit 0 means complete
evidence, 1 means incomplete/invalid evidence, 2 means CLI misuse. Markdown
is written only when explicitly requested and all evidence is complete.
"""

import argparse
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys


CONFIGS = ("A", "B", "Best")
TOKENS = ("input", "cacheRead", "cacheWrite", "output")
ROOT = Path(__file__).resolve().parents[1]
EFFECTIVE_BASIS = "computed at configured effective rates, billing not independently audited"
NOTES = {
    "scope": "Evidence accounting only; no claim of benchmark success.",
    "sources": "Trial result.json and agent/trp2-receipts.jsonl; job result.json is not a trial.",
    "configurations": "Manifest configuration must match agent_result.metadata.configuration. A/B additionally require task_start.configuration, observer_loaded=true, plugin_loaded=false. Best requires plugin_loaded=true. Any other receipt configuration declarations must agree. Labels do not certify policy equivalence.",
    "calls": "Every usage record is counted, including decision.purpose=handoff-summary; costs, tokens and elapsed medians include summaries. entry_appended/cache_reset journal events are not inference calls.",
    "execution_failures": "Setup/provider failures and unknown usage reject evidence. The specifically recognized, fully metered native handoff summary token-cap failure with verifier reward 0 is retained as a failed task; completeness describes evidence, not agent success.",
    "pass": "Valid single-step verifier rewards.reward == 1; 0 is a failed task. Exceptions invalidate evidence except the narrowly recognized, metered plugin summary failure.",
    "tokens": "Receipt input excludes cacheRead/cacheWrite; Harbor n_input_tokens includes both.",
    "cost": "USD; provider actual and catalog estimate stay separate. Reservations/chargedUsd are not actual costs.",
    "buckets": "Actual buckets require explicit costBucketsUsd and costBucketsSource=provider, summing to provider usd. Pi normalizedCost and unprovenanced legacy costBucketsUsd are estimates only, even with totalFromProvider=true.",
    "normalized_cost": "usage.normalizedCost is copied from Pi message.usage.cost. Its buckets need not sum to provider usd (provider total can differ from catalog rates). normalizedUsd is the sum of call usd, possibly mixing actuals and estimates; it is not actual spend.",
    "legacy_receipts": "Without normalizedUsd, legacy task_receipt.actualUsd is reconciled only as a mixed normalized sum. Provider actual is reconstructed from per-call provenance, never trusted from that legacy field.",
    "paid_prices": "With --pricing, required cost figures use reported token bucket * configured effective USD per million / 1e6. Billing is not independently audited; these are not provider-reported amounts. List-rate computations and SDK observations remain separate. Without pricing, strict provider-actual completeness applies.",
    "uncached_input_cost": "input + cacheWrite USD; cacheWrite also shown separately; cached input = cacheRead USD.",
    "cost_per_passed": "Total provider USD over all counted tasks / passes; null when passes == 0 or cost unknown.",
    "bucket_cost_per_passed": "Each total provider cost bucket over all counted tasks / passes, with the same null rules.",
    "computed_cost_per_passed": "For computed_effective/list fields, sum token-derived configured bucket costs across all counted tasks / passes; null for zero passes. cached input = cacheRead, uncached input = input + cacheWrite. No configured amount is labeled provider-reported.",
    "cache_hit_rate": "sum(cacheRead tokens) / sum(input + cacheRead + cacheWrite tokens); null for zero denominator.",
    "median_call_elapsed": "Median of usage.elapsedMs over calls, in milliseconds; not median of trial medians.",
    "walltime": "Trial finished_at - started_at, seconds, including environment/agent setup and verification. Setup/cache differences do not establish routing speed improvements.",
    "agent_execution": "Harbor agent_execution.finished_at - started_at, seconds; separate from full trial walltime. Missing legacy phase timestamps remain null.",
    "blocked": "Explicit blocked=true with no selected route or usage is non-dispatched; no zero usage is fabricated. Only usage-paired decisions establish dispatch.",
    "switchcount": "Adjacent admitted-route changes in (provider, model); effort_changes counts effort changes independently, including simultaneous model changes. In complete evidence each route has one completed call. First route is not a switch; reset per task.",
    "pinnedA": "pinnedACounterfactualUsd (legacy pinnedAUsd), if non-null, is a counterfactual estimate, never measured baseline evidence.",
    "null": "Unknown/unsupported (or zero-denominator ratio); see errors. No missing value becomes zero.",
}


def object_no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def parse_json(text):
    return json.loads(text, object_pairs_hook=object_no_duplicates,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON number")))


def load_json(path):
    return parse_json(path.read_text(encoding="utf-8-sig"))


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def integer(value):
    return type(value) is int and value >= 0


def close(left, right):
    return number(left) and number(right) and math.isclose(left, right, rel_tol=1e-9, abs_tol=1e-12)


def nullable_close(left, right):
    return left is None and right is None or close(left, right)


def valid_cost_buckets(buckets):
    return isinstance(buckets, dict) and set(buckets) == set(TOKENS) and all(number(buckets.get(k)) for k in TOKENS)


def normalized_buckets(call):
    # Legacy buckets did not carry independent provider provenance.
    return call.get("normalizedCost", call.get("costBucketsUsd"))


def known_sum(values):
    values = list(values)
    return math.fsum(values) if values and all(number(v) for v in values) else None


def validate_pricing(document):
    if not isinstance(document, dict) or document.get("schema_version", 1) != 1:
        raise ValueError("unsupported pricing schema; expected schema_version 1")
    if not isinstance(document.get("version"), str) or not document["version"].strip():
        raise ValueError("pricing requires a public version label")
    models = document.get("models")
    if not isinstance(models, dict) or not models:
        raise ValueError("pricing requires a nonempty models mapping")
    for model, entry in models.items():
        if not isinstance(model, str) or "/" not in model or not all(model.split("/", 1)) or not isinstance(entry, dict):
            raise ValueError("pricing model keys must be provider/model")
        for key in ("effectiveUsdPerMillion", "listUsdPerMillion"):
            if not valid_cost_buckets(entry.get(key)):
                raise ValueError(model + ": " + key + " requires four finite nonnegative bucket rates")
        if entry.get("effectiveBasis") not in ("user-declared-free-tier", "provider-free-route"):
            raise ValueError(model + ": unsupported/missing effectiveBasis")
        if entry.get("verifiedBilling") is not False:
            raise ValueError(model + ": verifiedBilling must explicitly be false")
        refs = entry.get("references")
        if not isinstance(refs, list) or not refs or not all(isinstance(ref, str) and re.match(r"https?://[^\s/]+", ref) for ref in refs):
            raise ValueError(model + ": references must contain public HTTP(S) URLs")
    return document


def priced_costs(calls, pricing, require):
    totals = {basis: {k: [] for k in TOKENS} for basis in ("effective", "list")}
    used = {}
    for call in calls:
        identity = str(call.get("provider")) + "/" + str(call.get("model"))
        entry = pricing["models"].get(identity)
        require(entry is not None, "pricing missing model " + identity)
        if entry is not None:
            used[identity] = entry
        for basis in totals:
            for key in TOKENS:
                tokens = call.get(key)
                value = tokens * entry[basis + "UsdPerMillion"][key] / 1e6 if entry is not None and integer(tokens) else None
                require(value is not None and number(value), "unknown computed " + basis + " cost: " + identity + "/" + key)
                totals[basis][key].append(value if number(value) else None)
    return {basis: {k: known_sum(values) for k, values in buckets.items()} for basis, buckets in totals.items()}, used


def official_ids():
    ids = re.findall(r"^([^\s:]+):\s+https://hub\.harborframework\.com/tasks/swe-rebench/", (ROOT / "HELDOUT.md").read_text(encoding="utf-8-sig"), re.M)
    if len(ids) != 5 or len(set(ids)) != 5:
        raise ValueError("HELDOUT.md must define exactly five unique official task IDs")
    return sorted(ids)


def matches_task_name(name, task_id):
    # Never strip arbitrary prefixes, whitespace, paths, or repeated namespaces.
    return name == task_id or name == "swe-rebench/" + task_id


def phase_duration(result, require):
    phase = result.get("agent_execution")
    if phase is None:
        return None
    try:
        start, end = [datetime.fromisoformat(phase[k].replace("Z", "+00:00")) for k in ("started_at", "finished_at")]
        duration = (end - start).total_seconds()
        require(number(duration), "negative/nonfinite agent_execution duration")
        trial_start, trial_end = [datetime.fromisoformat(result[k].replace("Z", "+00:00")) for k in ("started_at", "finished_at")]
        require(trial_start <= start <= end <= trial_end, "agent_execution outside trial timestamps")
        return duration if number(duration) else None
    except (KeyError, ValueError, TypeError, AttributeError):
        require(False, "missing/invalid agent_execution timestamps")
        return None


def blocked_decision(decision):
    reason = decision.get("blocked")
    explicit = reason is True or isinstance(reason, str) and reason in {
        "request-limit", "budget", "floor-or-unavailable", "invalid-engine-choice", "invalid-summary-route", "routing-state-unavailable"}
    return explicit and decision.get("selected") is None and decision.get("dispatched") is not True


SUMMARY_FAILURE = "native-provider-handoff-summary-failed"


def retained_summary_failure(result, records, configuration):
    """Recognize only the observed scored plugin failure; all normal audits still apply."""
    metadata = (result.get("agent_result") or {}).get("metadata") or {}
    exception = result.get("exception_info") or {}
    reward = ((result.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    if not (configuration == "Best" and metadata.get("configuration") == "Best"
            and metadata.get("plugin_loaded") is True
            and type(metadata.get("exit_code")) is int and metadata["exit_code"] == 1
            and exception.get("exception_type") == "RuntimeError"
            and exception.get("exception_message") == "Routed Pi exited with status 1"
            and result.get("reward_valid") is True and type(reward) in (int, float) and reward == 0):
        return False
    endings = [r for r in records if r.get("type") == "task_receipt"]
    failures = [r for r in records if r.get("type") == "task_error"]
    calls = [r for r in records if r.get("type") == "usage"]
    decisions = [r for r in records if r.get("type") == "decision"]
    if not (len(endings) == len(failures) == 1 and len(calls) >= 2 and decisions
            and records[-1] is endings[0] and endings[0].get("failure") == SUMMARY_FAILURE
            and type(endings[0].get("unknownUsage")) is int and endings[0]["unknownUsage"] == 0
            and failures[0].get("reason") == SUMMARY_FAILURE
            and records.index(calls[-1]) < records.index(failures[0]) < len(records) - 1
            and decisions[-1].get("purpose") == "handoff-summary"
            and decisions[-1].get("reason") == "native-provider-handoff-summary"
            and decisions[-1].get("sequence") == calls[-1].get("sequence")
            and (decisions[-1].get("selected") or {}).get("output") == 2048
            and calls[-1].get("stopReason") == "length" and calls[-1].get("output") == 2048):
        return False
    return all(c.get("measured") is True and c.get("modelMatches") is True
               and c.get("stopReason") in ("stop", "toolUse", "length")
               and all(integer(c.get(k)) for k in (*TOKENS, "totalTokens"))
               and number(c.get("usd")) and number(c.get("elapsedMs"))
               and c.get("costSource") in ("provider", "catalog") for c in calls) and not any(
        r.get("type") in ("usage_missing", "error", "exception", "provider_error")
        or r.get("exception") or r.get("error") for r in records)


def retained_metered_failure(result, records, configuration):
    if retained_summary_failure(result, records, configuration):
        return True
    metadata = (result.get("agent_result") or {}).get("metadata") or {}
    exception = result.get("exception_info") or {}
    reward = ((result.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    calls = [r for r in records if r.get("type") == "usage"]
    decisions = [r for r in records if r.get("type") == "decision"]
    endings = [r for r in records if r.get("type") == "task_receipt"]
    return (metadata.get("configuration") == configuration and metadata.get("exit_code") == 1
            and exception.get("exception_type") == "RuntimeError"
            and exception.get("exception_message") == "Routed Pi exited with status 1"
            and result.get("reward_valid") is True and type(reward) in (int, float) and reward in (0, 1)
            and len(endings) == 1 and records[-1] is endings[0]
            and endings[0].get("unknownUsage") == 0 and bool(calls) and bool(decisions)
            and blocked_decision(decisions[-1]) and decisions[-1].get("blocked") in ("request-limit", "budget")
            and all(c.get("measured") is True and c.get("modelMatches") is True
                    and c.get("stopReason") in ("stop", "toolUse", "length")
                    and all(integer(c.get(k)) for k in (*TOKENS, "totalTokens"))
                    and number(c.get("usd")) and number(c.get("elapsedMs")) for c in calls))


def execution_fields(result, records, retained):
    metadata = (result.get("agent_result") or {}).get("metadata") or {}
    reasons = [r.get("reason") for r in records if r.get("type") == "task_error"]
    failure = next((r.get("failure") for r in records if r.get("type") == "task_receipt" and r.get("failure") is not None), None)
    failed = bool(result.get("exception_info")) or bool(reasons) or failure is not None or metadata.get("exit_code") not in (0, None)
    return {"execution_status": "failed" if failed else "succeeded" if type(metadata.get("exit_code")) is int and metadata["exit_code"] == 0 else "unknown",
            "execution_exit_code": metadata.get("exit_code"),
            "execution_failure_reason": next((r.get("blocked") for r in reversed(records) if r.get("type") == "decision" and blocked_decision(r)), SUMMARY_FAILURE) if retained else failure if failure is not None else reasons[0] if reasons else (result.get("exception_info") or {}).get("exception_message"),
            "retained_agent_runtime_failure": retained}


def accounting_usage(call):
    """A provider error's zero placeholders are not measured usage."""
    known_tokens = (call.get("modelMatches") is True and call.get("stopReason") in ("stop", "length", "toolUse")
                    and all(integer(call.get(k)) for k in (*TOKENS, "totalTokens")))
    if call.get("measured") is True and known_tokens or known_tokens and call.get("usd") is None:
        return dict(call)
    return {**call, **{k: None for k in (*TOKENS, "totalTokens", "usd")},
            "normalizedCost": {k: None for k in TOKENS},
            "costBucketsUsd": {k: None for k in TOKENS},
            "evidence_issue": "Unmeasured/failed provider response; recorded zero placeholders are unknown, not measured zero."}


def analyze_trial(directory, task_id, configuration, pricing=None, allow_incomplete_evidence=False):
    errors = []
    warnings = []

    def require(condition, message):
        if not condition:
            errors.append(message)

    result_path = directory / "result.json"
    receipts_path = directory / "agent" / "trp2-receipts.jsonl"
    result = load_json(result_path)
    if not isinstance(result, dict):
        raise ValueError("trial result must be an object")
    try:
        records = [parse_json(line) for line in receipts_path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    except FileNotFoundError:
        if not allow_incomplete_evidence:
            raise
        records = []
        errors.append("missing receipt journal")
    if not all(isinstance(r, dict) for r in records):
        raise ValueError("receipt lines must be objects")
    require(result.get("schema_version", 1) == 1, "unsupported Harbor result schema")
    require(matches_task_name(result.get("task_name"), task_id), "trial task_name differs from manifest official ID")
    require(isinstance(result.get("id"), str) and bool(result["id"]), "missing trial id")
    retained_failure = retained_metered_failure(result, records, configuration)
    require(not result.get("exception_info") or retained_failure, "trial execution exception")
    require(not result.get("step_results"), "multi-step evidence unsupported")
    reward = (result.get("verifier_result") or {}).get("rewards", {}).get("reward")
    valid_reward = result.get("reward_valid") is True and type(reward) in (int, float) and reward in (0, 1)
    require(valid_reward, "missing/invalid binary verifier reward or reward_valid")
    walltime = None
    try:
        start, finish = [datetime.fromisoformat(result[key].replace("Z", "+00:00")) for key in ("started_at", "finished_at")]
        walltime = (finish - start).total_seconds()
        require(number(walltime), "negative/nonfinite trial walltime")
        if not number(walltime):
            walltime = None
    except (KeyError, ValueError, TypeError):
        errors.append("missing/invalid trial timestamps")
    agent_duration = phase_duration(result, require)
    agent = result.get("agent_result") or {}
    metadata = agent.get("metadata") or {}
    require(retained_failure or metadata.get("exit_code") == 0 and type(metadata.get("exit_code")) is int, "missing/nonzero agent exit_code")
    require(configuration in CONFIGS, "unknown manifest configuration")
    require(metadata.get("configuration") == configuration, "metadata.configuration missing or differs from manifest")
    if configuration == "Best":
        require(metadata.get("plugin_loaded") is True, "Best requires plugin_loaded=true")
    elif configuration in ("A", "B"):
        require(metadata.get("observer_loaded") is True, "baseline requires observer_loaded=true")
        require(metadata.get("plugin_loaded") is False, "baseline requires plugin_loaded=false")
    starts = [r for r in records if r.get("type") == "task_start"]
    endings = [r for r in records if r.get("type") == "task_receipt"]
    calls = [r for r in records if r.get("type") == "usage"]
    decisions = [r for r in records if r.get("type") == "decision"]
    require(len(starts) == len(endings) == 1, "require exactly one task_start and final task_receipt")
    if configuration in ("A", "B"):
        require(len(starts) == 1 and starts[0].get("configuration") == configuration, "baseline task_start.configuration missing or differs from manifest")
    for record in records:
        if "configuration" in record:
            require(record["configuration"] == configuration, "receipt configuration differs from manifest/metadata")
    require(bool(records) and records[0].get("type") == "task_start" and records[-1].get("type") == "task_receipt", "receipts truncated or not ordered start-to-finish")
    receipt_ids = {r.get("id") for r in records}
    require(len(receipt_ids) == 1 and all(isinstance(v, str) and v for v in receipt_ids), "inconsistent/missing receipt session ID")
    task_failed = any(r.get("type") == "task_error" or r.get("type") == "task_receipt" and r.get("failure") is not None for r in records)
    require(not task_failed or retained_failure, "task_error event or non-null task_receipt.failure")
    require(not any(r.get("type") in ("usage_missing", "error", "exception", "provider_error") or r.get("exception") or r.get("error") for r in records), "provider exception or missing usage event")
    require(bool(calls), "no usage records")
    admitted = [d for d in decisions if not blocked_decision(d)]
    decision_sequences = [d.get("sequence") for d in decisions]
    require(all(integer(s) and s > 0 for s in decision_sequences) and decision_sequences == list(range(1, len(decisions) + 1)), "duplicate/missing/out-of-order decision sequence")
    sequences = [r.get("sequence") for r in calls]
    require(all(integer(s) and s > 0 for s in sequences) and sequences == sorted(set(sequences)), "duplicate/missing/out-of-order counted call sequence")
    require([r.get("sequence") for r in admitted] == sequences, "decision/usage sequences do not reconcile")
    require(all(isinstance(d.get("selected"), dict) and not d.get("blocked") and d.get("dispatched") is not False for d in admitted), "invalid/blocked admitted decision")
    selected = {d.get("sequence"): d.get("selected") or {} for d in decisions}
    purposes = {d.get("sequence"): d.get("purpose") for d in decisions}
    pending_sequence = None
    for record in records:
        if record.get("type") == "decision":
            require(pending_sequence is None, "new decision before previous call settled")
            pending_sequence = None if blocked_decision(record) else record.get("sequence")
        elif record.get("type") == "usage":
            require(pending_sequence is not None and pending_sequence == record.get("sequence"), "usage precedes or mismatches decision")
            pending_sequence = None
    require(pending_sequence is None, "unsettled final decision")
    monetary_only_unknown = 0
    for call in calls:
        missing_cost_only = (pricing is not None and call.get("measured") is False and call.get("usd") is None
                             and all(integer(call.get(k)) for k in (*TOKENS, "totalTokens"))
                             and call.get("modelMatches") is True and call.get("stopReason") in ("stop", "length", "toolUse"))
        monetary_only_unknown += missing_cost_only
        require((call.get("measured") is True or missing_cost_only) and call.get("modelMatches") is True, "unmeasured usage or model mismatch")
        require(call.get("stopReason") in ("stop", "length", "toolUse"), "provider execution failure/unknown stopReason")
        require(all(integer(call.get(k)) for k in (*TOKENS, "totalTokens")), "unknown required token usage")
        if all(integer(call.get(k)) for k in (*TOKENS, "totalTokens")):
            require(sum(call[k] for k in TOKENS) == call["totalTokens"], "token buckets do not sum to totalTokens")
        require(number(call.get("elapsedMs")), "unknown required per-call elapsedMs")
        require(all(isinstance(call.get(k), str) and call[k] for k in ("provider", "model", "effort")), "unknown call identity")
        require(call.get("dispatched") is not False, "usage contradicts non-dispatched status")
        decision = selected.get(call.get("sequence"), {})
        require(all(call.get(k) == decision.get(k) for k in ("provider", "model", "effort")), "usage identity differs from selected decision")
        require(number(call.get("usd")) or pricing is not None and call.get("usd") is None, "unknown usage cost")
        source = call.get("costSource")
        require(source in ("provider", "catalog") or pricing is not None and source in (None, "unknown"), "unknown cost provenance")
        require((source == "provider") == (call.get("costFromProvider") is True), "inconsistent cost provenance")
        if "normalizedCost" in call or "costBucketsUsd" in call:
            if pricing is not None and not valid_cost_buckets(normalized_buckets(call)):
                warnings.append("SDK normalized cost buckets incomplete; configured costs use reported tokens independently.")
            else:
                require(valid_cost_buckets(normalized_buckets(call)), "unknown/invalid normalized cost buckets")
        if call.get("costBucketsSource") == "provider":
            buckets = call.get("costBucketsUsd")
            require(valid_cost_buckets(buckets), "invalid provider-reported cost buckets")
            if valid_cost_buckets(buckets):
                require(source == "provider" and close(math.fsum(buckets.values()), call.get("usd")), "provider cost buckets do not reconcile with provider usage.usd")
    calls = [accounting_usage(c) for c in calls]
    ending = endings[0] if len(endings) == 1 else {}
    require(type(ending.get("unknownUsage")) is int and ending["unknownUsage"] == monetary_only_unknown, "unknownUsage missing/nonzero beyond monetary-only gaps covered by pricing")
    if monetary_only_unknown:
        warnings.append("SDK monetary usage unavailable for some calls; required costs computed from known reported tokens at configured rates.")
    for key, count in (("completed", len(calls)), ("successful", len(calls)), ("decisions", len(decisions))):
        require(type(ending.get(key)) is int and ending[key] == count, "task_receipt " + key + " does not reconcile")
    normalized_usd = known_sum(c.get("usd") for c in calls)
    actual = normalized_usd if calls and all(c.get("costSource") == "provider" and c.get("costFromProvider") is True for c in calls) else None
    if "normalizedUsd" in ending:
        require(nullable_close(ending["normalizedUsd"], normalized_usd), "task_receipt normalizedUsd does not reconcile")
        require("actualUsd" in ending and nullable_close(ending.get("actualUsd"), actual), "task_receipt provider-only actualUsd does not reconcile")
    else:
        warnings.append("Legacy task_receipt.actualUsd is a mixed normalized sum, not trusted as provider actual; see per-call provenance.")
        require("actualUsd" in ending and nullable_close(ending.get("actualUsd"), normalized_usd), "legacy task_receipt actualUsd mixed sum does not reconcile")
    normalized = {k: known_sum((normalized_buckets(c) or {}).get(k) for c in calls) for k in TOKENS}
    if "normalizedCost" in ending:
        require(isinstance(ending["normalizedCost"], dict) and set(ending["normalizedCost"]) == set(TOKENS)
                and all(nullable_close(ending["normalizedCost"].get(k), normalized[k]) for k in TOKENS), "task_receipt normalizedCost does not reconcile")
    require(metadata.get("usage_records") == len(calls), "Harbor usage_records does not reconcile")
    tokens = {key: known_sum(c.get(key) for c in calls) for key in TOKENS}
    for key, expected in (("n_input_tokens", known_sum(tokens[k] for k in TOKENS[:3])), ("n_cache_tokens", tokens["cacheRead"]), ("n_output_tokens", tokens["output"])):
        require(close(agent.get(key), expected), "Harbor " + key + " does not reconcile")
    if pricing is None:
        require(actual is not None, "unsupported gap: total provider-reported actual cost unavailable (catalog is an estimate)")
    if actual is not None:
        require(close(agent.get("cost_usd"), actual), "Harbor cost_usd differs from provider actual")
    valid_buckets = all(c.get("costBucketsSource") == "provider"
                        and valid_cost_buckets(c.get("costBucketsUsd"))
                        and close(math.fsum(c["costBucketsUsd"][k] for k in TOKENS), c.get("usd"))
                        for c in calls)
    buckets = {k: known_sum(c["costBucketsUsd"][k] for c in calls) if actual is not None and valid_buckets else None for k in TOKENS}
    if pricing is None:
        require(all(number(v) for v in buckets.values()), "unsupported gap: explicit provider-reported cost bucket actuals unavailable")
    computed = {basis: {k: None for k in TOKENS} for basis in ("effective", "list")}
    pricing_models = {}
    if pricing is not None:
        computed, pricing_models = priced_costs(calls, pricing, require)
    identities = [tuple((d.get("selected") or {}).get(k) for k in ("provider", "model", "effort")) for d in admitted if d.get("selected")]
    switches = sum(a[:2] != b[:2] for a, b in zip(identities, identities[1:]))
    effort_changes = sum(a[2] != b[2] for a, b in zip(identities, identities[1:]))
    for key, expected in (("providerModelSwitches", switches), ("effortChanges", effort_changes)):
        if key in ending:
            require(type(ending[key]) is int and ending[key] == expected, "task_receipt " + key + " does not reconcile")
    pinned = [r[k] for r in records for k in ("pinnedACounterfactualUsd", "pinnedAUsd") if r.get(k) is not None]
    if pinned:
        require(len(pinned) == 1 and number(pinned[0]), "pinnedAUsd must be one finite counterfactual estimate per trial")
    journal_complete = bool(records) and len(endings) == 1 and records[-1].get("type") == "task_receipt"
    response_sequence_complete = (journal_complete and not any(r.get("type") == "usage_missing" for r in records)
                                  and [d.get("sequence") for d in admitted] == [c.get("sequence") for c in calls])
    observed_tokens = dict(tokens)
    if not response_sequence_complete:
        warnings.append("Journal is an incomplete prefix; observed responses are not certified whole-run totals.")
        tokens = {k: None for k in TOKENS}
        actual = normalized_usd = None
        normalized = {k: None for k in TOKENS}
        buckets = {k: None for k in TOKENS}
        computed = {basis: {k: None for k in TOKENS} for basis in ("effective", "list")}
    if retained_failure:
        warnings.append("Fully metered runtime/policy stop retained with its actual verifier outcome; execution failure does not erase measured costs.")
    report = {
        **execution_fields(result, records, retained_failure),
        "task_id": task_id, "configuration": configuration, "trial_directory": str(directory),
        "trial_id": result.get("id"), "receipt_id": next(iter(receipt_ids)) if len(receipt_ids) == 1 else None,
        "configuration_evidence": {"metadata_configuration": metadata.get("configuration"),
                                   "task_start_configuration": starts[0].get("configuration") if len(starts) == 1 else None,
                                   "plugin_loaded": metadata.get("plugin_loaded"), "observer_loaded": metadata.get("observer_loaded")},
        "sources": {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (result_path, receipts_path) if p == result_path or records},
        "passed": reward == 1 if allow_incomplete_evidence and valid_reward else reward == 1 if retained_failure else reward == 1 if valid_reward and not result.get("exception_info") and not task_failed else None,
        "evidence_mode": "incomplete-evidence-snapshot" if allow_incomplete_evidence else "strict",
        "unknown_usage_records": sum(c.get("evidence_issue") is not None for c in calls) if records else None,
        "walltime_seconds": walltime, "agent_execution_seconds": agent_duration,
        "recorded_calls": len(calls) if records else None, "journal_complete": journal_complete, "observed_response_tokens": observed_tokens,
        "response_sequence_complete": response_sequence_complete,
        "calls": len(calls) if response_sequence_complete else None, "dispatched_calls": len(calls) if response_sequence_complete else None,
        "blocked_decisions": sum(blocked_decision(d) for d in decisions) if records else None, "tokens": tokens,
        "handoff_summary_calls": sum(purposes.get(c.get("sequence")) == "handoff-summary" for c in calls) if records else None,
        "total_cost_usd_actual": actual, "cost_buckets_usd_actual": buckets,
        "cost_basis": EFFECTIVE_BASIS if pricing is not None else "provider-reported actuals required; no configured pricing",
        "cost_buckets_usd_computed_effective": computed["effective"],
        "cost_buckets_usd_computed_list": computed["list"],
        "pricing_models": pricing_models,
        "normalized_usd": normalized_usd, "normalized_cost_buckets_usd_estimate": normalized,
        "provider_reported_usd_known_subtotal": known_sum(c.get("usd") for c in calls if c.get("costSource") == "provider"),
        "catalog_estimate_usd_known_subtotal": known_sum(c.get("usd") for c in calls if c.get("costSource") == "catalog"),
        "call_elapsed_ms": [c.get("elapsedMs") for c in calls] + ([] if response_sequence_complete else [None]),
        "switchcount": switches if response_sequence_complete else None, "provider_model_switches": switches if response_sequence_complete else None, "effort_changes": effort_changes if response_sequence_complete else None,
        "pinnedA_counterfactual_estimate_usd": pinned[0] if len(pinned) == 1 and number(pinned[0]) else None,
        "errors": sorted(set(errors)), "warnings": warnings, "complete": not errors,
    }
    report.update(figures([report]))
    return report


def figures(trials):
    passes = sum(t["passed"] is True for t in trials) if trials and all(type(t["passed"]) is bool for t in trials) else None
    total = known_sum(t["total_cost_usd_actual"] for t in trials)
    tokens = {k: known_sum(t["tokens"][k] for t in trials) for k in TOKENS}
    buckets = {k: known_sum(t["cost_buckets_usd_actual"][k] for t in trials) for k in TOKENS}
    normalized_usd = known_sum(t["normalized_usd"] for t in trials)
    normalized = {k: known_sum(t["normalized_cost_buckets_usd_estimate"][k] for t in trials) for k in TOKENS}
    elapsed = [value for t in trials for value in t["call_elapsed_ms"]]
    denominator = known_sum(tokens[k] for k in TOKENS[:3])
    computed = {basis: {k: known_sum(t["cost_buckets_usd_computed_" + basis][k] for t in trials) for k in TOKENS} for basis in ("effective", "list")}
    result = {"passes": passes, "total": len(trials), "total_cost_usd_actual": total,
            "calls": known_sum(t["calls"] for t in trials),
            "handoff_summary_calls": known_sum(t["handoff_summary_calls"] for t in trials),
            "normalized_usd": normalized_usd, "normalized_cost_buckets_usd_estimate": normalized,
            "normalized_usd_per_passed": normalized_usd / passes if passes and normalized_usd is not None else None,
            "normalized_buckets_usd_per_passed_estimate": {k: v / passes if passes and v is not None else None for k, v in normalized.items()},
            "cost_per_passed_usd_actual": total / passes if passes and total is not None else None,
            "cost_per_passed_buckets_usd_actual": {k: v / passes if passes and v is not None else None for k, v in buckets.items()},
            "provider_reported_usd_known_subtotal": known_sum(t["provider_reported_usd_known_subtotal"] for t in trials),
            "catalog_estimate_usd_known_subtotal": known_sum(t["catalog_estimate_usd_known_subtotal"] for t in trials),
            "cost_buckets_usd_actual": buckets, "tokens": tokens,
            "cached_input_cost_usd_actual": buckets["cacheRead"],
            "uncached_input_cost_usd_actual": known_sum(buckets[k] for k in ("input", "cacheWrite")),
            "output_cost_usd_actual": buckets["output"],
            "cache_hit_rate": tokens["cacheRead"] / denominator if denominator else None,
            "median_call_elapsed_ms": statistics.median(elapsed) if elapsed and all(number(v) for v in elapsed) else None,
            "switchcount": known_sum(t["switchcount"] for t in trials),
            "provider_model_switches": known_sum(t["provider_model_switches"] for t in trials),
            "effort_changes": known_sum(t["effort_changes"] for t in trials),
            "per_task_walltime_seconds": {t["task_id"]: t["walltime_seconds"] for t in trials},
            "per_task_agent_execution_seconds": {t["task_id"]: t["agent_execution_seconds"] for t in trials},
            "dispatched_calls": known_sum(t["dispatched_calls"] for t in trials),
            "blocked_decisions": known_sum(t["blocked_decisions"] for t in trials)}
    for basis, values in computed.items():
        suffix = "_usd_computed_" + basis
        computed_total = known_sum(values.values())
        result["cost_buckets" + suffix] = values
        result["total_cost" + suffix] = computed_total
        result["cost_per_passed" + suffix] = computed_total / passes if passes and computed_total is not None else None
        result["cost_per_passed_buckets" + suffix] = {k: v / passes if passes and v is not None else None for k, v in values.items()}
        result["cached_input_cost" + suffix] = values["cacheRead"]
        result["uncached_input_cost" + suffix] = known_sum(values[k] for k in ("input", "cacheWrite"))
        result["output_cost" + suffix] = values["output"]
    result["cost_basis"] = trials[0]["cost_basis"] if trials and len({t["cost_basis"] for t in trials}) == 1 else None
    return result


def summarize(manifest_path, pricing_path=None, allow_incomplete_evidence=False):
    ids = official_ids()
    pricing = validate_pricing(load_json(pricing_path)) if pricing_path is not None else None
    manifest = load_json(manifest_path)
    if not isinstance(manifest, dict) or set(manifest) != set(ids):
        raise ValueError("manifest must contain exactly the five official HELDOUT.md task IDs")
    trials, errors = [], []
    seen_paths, seen_trials, seen_receipts, seen_hashes = set(), set(), set(), set()
    for task in ids:
        entries = manifest[task]
        if not isinstance(entries, dict) or set(entries) != set(CONFIGS):
            errors.append(task + ": require exactly configurations A, B, Best")
            continue
        for configuration in CONFIGS:
            label = task + "/" + configuration
            try:
                if not isinstance(entries[configuration], str) or not entries[configuration].strip():
                    raise ValueError("trial directory must be a nonempty path string")
                directory = (manifest_path.parent / entries[configuration]).resolve()
                if directory in seen_paths:
                    raise ValueError("duplicate counted pair: reused trial directory")
                seen_paths.add(directory)
                trial = analyze_trial(directory, task, configuration, pricing, allow_incomplete_evidence)
                for value, seen, name in ((trial["trial_id"], seen_trials, "trial ID"), (trial["receipt_id"], seen_receipts, "receipt session ID"), (trial["sources"].get(str(directory / "agent" / "trp2-receipts.jsonl")), seen_hashes, "receipt content")):
                    if value is not None:
                        if value in seen:
                            trial["errors"].append("duplicate counted pair: reused " + name)
                        seen.add(value)
                trial["complete"] = not trial["errors"]
                trials.append(trial)
                errors.extend(label + ": " + e for e in trial["errors"])
            except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
                errors.append(label + ": " + str(exc))
    aggregates = {}
    for configuration in CONFIGS:
        rows = [t for t in trials if t["configuration"] == configuration]
        aggregates[configuration] = figures(rows) if len(rows) == 5 else None
    return {"schema_version": 1, "complete": not errors and len(trials) == 15,
            "evidence_mode": "incomplete-evidence-snapshot" if allow_incomplete_evidence else "strict",
            "cost_basis": EFFECTIVE_BASIS if pricing is not None else "provider-reported actuals required; no configured pricing",
            "pricing": {"path": str(pricing_path), "sha256": hashlib.sha256(pricing_path.read_bytes()).hexdigest(), "document": pricing} if pricing is not None else None,
            "expected_pairs": 15, "loaded_pairs": len(trials), "official_task_ids": ids,
            "errors": errors, "configurations": aggregates, "trials": trials, "notes": NOTES}


def markdown(report):
    priced = report.get("pricing") is not None
    suffix = "_usd_computed_effective" if priced else "_usd_actual"
    label = "Configured effective USD" if priced else "Provider actual USD"
    lines = ["# Harbor evidence accounting", "", NOTES["scope"], "", report.get("cost_basis", ""), "",
             f"| Configuration | Passes/total | {label} | USD/pass | Cache hit rate | Median call ms | Model switches | Effort changes |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for config, row in report["configurations"].items():
        lines.append(f"| {config} | {row['passes']}/{row['total']} | {row['total_cost' + suffix]} | {row['cost_per_passed' + suffix]} | {row['cache_hit_rate']} | {row['median_call_elapsed_ms']} | {row['switchcount']} | {row['effort_changes']} |")
    lines.extend(["", "Full figures, source SHA-256 digests, units, and formulas:", "", "```json", json.dumps(report, indent=2, sort_keys=True, allow_nan=False), "```", ""])
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--pricing", type=Path, help="Versioned public pricing JSON; compute costs at configured effective rates, billing not independently audited")
    parser.add_argument("--allow-incomplete-evidence", action="store_true", help="Preserve verifier outcomes despite execution/evidence gaps; unknown usage remains null and incomplete reports still exit 1")
    parser.add_argument("--validate-only", action="store_true", help="Validate and emit JSON; write no files")
    parser.add_argument("--json-output", type=Path, help="Also save JSON (including incomplete evidence)")
    parser.add_argument("--markdown", type=Path, help="Explicitly write Markdown ONLY if all evidence is complete")
    args = parser.parse_args(argv)
    if args.validate_only and (args.markdown or args.json_output):
        parser.error("--validate-only cannot be combined with output-file flags")
    try:
        report = summarize(args.manifest.resolve(), args.pricing.resolve() if args.pricing else None, args.allow_incomplete_evidence)
    except (OSError, ValueError, TypeError) as exc:
        report = {"complete": False, "errors": [str(exc)], "notes": NOTES}
    payload = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    sys.stdout.write(payload)
    try:
        # Never overwrite manifest, official IDs, or source evidence with outputs.
        protected = {args.manifest.resolve(), (ROOT / "HELDOUT.md").resolve()}
        if args.pricing:
            protected.add(args.pricing.resolve())
        for trial in report.get("trials", []):
            protected.update(Path(p).resolve() for p in trial["sources"])
        destinations = [p.resolve() for p in (args.json_output, args.markdown) if p]
        if len(destinations) != len(set(destinations)) or any(p in protected for p in destinations):
            raise ValueError("output paths must be distinct and cannot overwrite evidence or manifest")
        if args.json_output:
            args.json_output.write_text(payload, encoding="utf-8")
        if args.markdown and report["complete"]:
            args.markdown.write_text(markdown(report), encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

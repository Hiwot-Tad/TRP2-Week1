#!/usr/bin/env python3
"""Export an existing 5 x A/B/Best evidence set; never execute trials.

Default is validation/dry-run. --write exports to --output (default repository).
Manifest: {official_id: {A: trial_path, B: trial_path, Best: trial_path}} or
[{task_id: official_id, configuration: A|B|Best, trial_path: path}, ...].
Paths are relative to the manifest. Existing output files are never overwritten.
Only explicit evidence names are read. No config/env/auth files are traversed.
result.json is exported with an explicit safe top-level allowlist, without config.
Saved log text is redacted heuristically; parent credential audit is still required.
"""
import argparse
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = ("A", "B", "Best")
ACCOUNTING = runpy.run_path(str(ROOT / "scripts" / "summarize-results.py"))
# No broad glob or recursive copy: add other audited Harbor log names explicitly.
OPTIONAL = ("agent/stdout.txt", "agent/stderr.txt",
            "agent/agent.log", "agent/setup-stdout.txt", "agent/setup-stderr.txt",
            "verifier/test-stderr.txt", "verifier/reward.json", "trial.log")
RESULT_FIELDS = ("schema_version", "id", "task_name", "trial_name", "trial_uri",
                 "task_id", "source", "task_checksum", "started_at", "finished_at",
                 "agent_result", "verifier_result", "reward_valid", "exception_info",
                 "step_results", "agent_execution", "environment_setup", "agent_setup", "verifier")
SENSITIVE_KEY = re.compile(r"(^|[_-])(env|environment|config|credentials?|secrets?|password|authorization|cookie|api[_-]?key|access[_-]?token|refresh[_-]?token|private[_-]?key)(s|[_-].*)?$", re.I)
ASSIGNMENT = re.compile(r"(?i)(\b[A-Z0-9_-]*(?:API[_-]?KEY|ACCESS[_-]?TOKEN|REFRESH[_-]?TOKEN|PASSWORD|SECRET|AUTHORIZATION|COOKIE)\b[\"']?\s*[:=]\s*)(?:\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\s,;}]+)")
TOKEN = re.compile(r"\b(?:sk-(?:or-v1-)?[A-Za-z0-9_-]{16,}|AIza[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9_]{20,})\b")
PRIVATE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S)

def redact(text):
    text = PRIVATE.sub("[REDACTED PRIVATE KEY]", text)
    text = ASSIGNMENT.sub(lambda m: m[1] + "[REDACTED]", text)
    text = re.sub(r"(?i)\bBearer\s+[^\s\"',;}]+", "Bearer [REDACTED]", text)
    text = re.sub(r"(https?://)[^\s/@]+:[^\s/@]+@", r"\1[REDACTED]@", text)
    return TOKEN.sub("[REDACTED TOKEN]", text)

def clean(value):
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items() if not SENSITIVE_KEY.search(k)}
    if isinstance(value, list):
        return [clean(v) for v in value]
    return redact(value) if isinstance(value, str) else value

def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result

def parse(text):
    return json.loads(text, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def require(condition, message):
    if not condition:
        raise ValueError(message)

def number(value):
    return type(value) in (float, int) and math.isfinite(value) and value >= 0

def identifiers(path):
    text = path.read_text(encoding="utf-8-sig")
    found = re.findall(r"^([^\s:]+):\s+https://hub\.harborframework\.com/tasks/swe-rebench/([^\s]+)\s*$", text, re.M)
    require(len(found) == 5 and len({a for a, _ in found}) == 5, "HELDOUT.md must define five unique IDs")
    require(all(a == b and re.fullmatch(r"[A-Za-z0-9_.-]+", a) and a not in (".", "..") for a, b in found),
            "official IDs must match their URL IDs and be safe unchanged path components")
    return sorted(a for a, _ in found)

def manifest_entries(value, ids):
    if isinstance(value, list):
        grouped = {}
        for item in value:
            require(isinstance(item, dict) and set(item) == {"task_id", "configuration", "trial_path"},
                    "list entries require task_id, configuration, trial_path")
            task, config = item["task_id"], item["configuration"]
            require(task in ids and config in CONFIGS, "unexpected manifest ID/configuration")
            require(config not in grouped.setdefault(task, {}), "duplicate manifest pair")
            grouped[task][config] = item["trial_path"]
        value = grouped
    require(isinstance(value, dict) and set(value) == set(ids), "manifest requires exactly the unchanged five HELDOUT IDs")
    for task in ids:
        require(isinstance(value[task], dict) and set(value[task]) == set(CONFIGS), task + ": require exactly A/B/Best")
        for config in CONFIGS:
            require(isinstance(value[task][config], str) and value[task][config].strip(), "trial paths must be nonempty strings")
            yield task, config, value[task][config]

def read_evidence(directory, relative):
    base = directory.resolve()
    path = directory / relative
    require(not path.is_symlink(), "symlink evidence refused: " + relative)
    resolved = path.resolve()
    require(resolved.is_relative_to(base), "evidence escapes trial: " + relative)
    require(path.is_file(), "missing evidence: " + relative)
    data = path.read_bytes()
    return data, {"path": str(resolved), "sha256": sha(data)}

def trial(directory, task, config):
    raw = {}
    sources = {}
    required = ("result.json", "agent/trp2-receipts.jsonl",
                "agent/pi-stdout.txt", "agent/pi-stderr.txt", "verifier/test-stdout.txt", "verifier/reward.txt")
    for name in required + OPTIONAL:
        if name in required or (directory / name).exists():
            raw[name], sources[name] = read_evidence(directory, name)
    result = parse(raw["result.json"].decode("utf-8-sig"))
    require(isinstance(result, dict), "result must be an object")
    require(result.get("schema_version", 1) == 1, "unsupported Harbor result schema")
    require(ACCOUNTING["matches_task_name"](result.get("task_name"), task), "result task_name differs from official ID")
    require(isinstance(result.get("id"), str) and result["id"], "missing trial ID")
    records = [parse(line) for line in raw["agent/trp2-receipts.jsonl"].decode("utf-8-sig").splitlines() if line.strip()]
    require(records and all(isinstance(r, dict) for r in records), "empty/invalid journal")
    retained_failure = ACCOUNTING["retained_metered_failure"](result, records, config)
    execution = ACCOUNTING["execution_fields"](result, records, retained_failure)
    require((not result.get("exception_info") or retained_failure) and not result.get("step_results"), "execution exception/multi-step trial is not complete evidence")
    for key in ("started_at", "finished_at"):
        require(isinstance(result.get(key), str), "missing trial timestamp")
    start, end = [datetime.fromisoformat(result[k].replace("Z", "+00:00")) for k in ("started_at", "finished_at")]
    require(end >= start, "negative trial duration")
    agent_duration = ACCOUNTING["phase_duration"](result, require)
    agent = result.get("agent_result") or {}
    metadata = agent.get("metadata") or {}
    require(metadata.get("configuration") == config, "configuration metadata mismatch")
    require(retained_failure or type(metadata.get("exit_code")) is int and metadata["exit_code"] == 0, "missing/nonzero agent exit status")
    require(metadata.get("plugin_loaded") is (config == "Best"), "plugin_loaded mismatch")
    if config != "Best":
        require(metadata.get("observer_loaded") is True, "baseline observer evidence missing")
    reward = ((result.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    require(result.get("reward_valid") is True and type(reward) in (int, float) and reward in (0, 1), "missing/invalid verifier outcome")
    require(float(raw["verifier/reward.txt"].decode("utf-8-sig").strip()) == reward, "reward.txt differs from result")
    starts = [r for r in records if r.get("type") == "task_start"]
    receipts = [r for r in records if r.get("type") == "task_receipt"]
    require(len(starts) == len(receipts) == 1 and records[0].get("type") == "task_start" and records[-1].get("type") == "task_receipt", "require one start and final receipt")
    identity = starts[0].get("id")
    require(isinstance(identity, str) and identity and all(r.get("id") == identity for r in records), "mixed/missing journal identities")
    for r in records:
        require("configuration" not in r or r["configuration"] == config, "journal configuration mismatch")
    if config != "Best":
        require(starts[0].get("configuration") == config, "missing baseline journal configuration")
    receipt = receipts[0]
    require((receipt.get("failure") is None and not any(r.get("type") == "task_error" for r in records) or retained_failure) and not any(r.get("type") in ("usage_missing", "error", "exception", "provider_error") or r.get("exception") or r.get("error") for r in records), "incomplete/failed task execution")
    require(type(receipt.get("unknownUsage")) is int and receipt["unknownUsage"] == 0, "unknown usage evidence")
    decisions = [r for r in records if r.get("type") == "decision"]
    usages = [r for r in records if r.get("type") == "usage"]
    admitted = [d for d in decisions if not ACCOUNTING["blocked_decision"](d)]
    require(decisions and usages and len(usages) == len(admitted), "missing decision/usage pairs")
    require(type(receipt.get("completed")) is int and type(receipt.get("decisions")) is int and receipt["completed"] == len(usages) and receipt["decisions"] == len(decisions), "receipt call counts disagree")
    require(type(receipt.get("successful")) is int and receipt["successful"] == len(usages), "receipt successful calls disagree")
    by_sequence = {}
    for usage in usages:
        sequence = usage.get("sequence")
        require(type(sequence) is int and sequence > 0 and sequence not in by_sequence, "duplicate/invalid usage sequence")
        require(all(number(usage.get(k)) for k in ("input", "output", "cacheRead", "cacheWrite", "totalTokens", "usd")), "missing/nonfinite actual usage; no values inferred")
        require(usage.get("stopReason") in ("stop", "length", "toolUse"), "provider execution failure/unknown stopReason")
        require(usage.get("dispatched") is not False, "usage contradicts non-dispatched status")
        require(all(type(usage.get(k)) is int and usage[k] >= 0 for k in ("input", "output", "cacheRead", "cacheWrite", "totalTokens")), "unknown required token usage")
        require(sum(usage[k] for k in ("input", "output", "cacheRead", "cacheWrite")) == usage["totalTokens"], "token buckets do not sum")
        require(number(usage.get("elapsedMs")), "unknown call elapsedMs")
        require(usage.get("modelMatches") is True and usage.get("measured") is True, "unmatched/unmeasured usage")
        require(all(isinstance(usage.get(k), str) and usage[k] for k in ("provider", "model", "effort")), "unknown usage identity")
        require(usage.get("costSource") in ("provider", "catalog"), "unknown cost provenance")
        require((usage["costSource"] == "provider") == (usage.get("costFromProvider") is True), "inconsistent cost provenance")
        by_sequence[sequence] = usage
    require([d.get("sequence") for d in decisions] == list(range(1, len(decisions) + 1)), "decision sequence gaps/duplicates")
    require([d.get("sequence") for d in admitted] == list(by_sequence), "decision/usage sequences do not reconcile")
    pending = None
    for record in records:
        if record.get("type") == "decision":
            require(pending is None, "new decision before previous usage")
            pending = None if ACCOUNTING["blocked_decision"](record) else record.get("sequence")
        elif record.get("type") == "usage":
            require(pending is not None and pending == record.get("sequence"), "usage precedes/mismatches decision")
            pending = None
    require(pending is None, "unsettled decision")
    require(metadata.get("usage_records") == len(usages), "Harbor usage_records mismatch")
    for key, buckets in (("n_input_tokens", ("input", "cacheRead", "cacheWrite")), ("n_cache_tokens", ("cacheRead",)), ("n_output_tokens", ("output",))):
        require(agent.get(key) == sum(u[k] for u in usages for k in buckets), "Harbor token totals mismatch: " + key)
    outcome = {**execution, "reward": reward, "passed": reward == 1, "reward_valid": True,
               "verifier_result": clean(result["verifier_result"]), "source_trial": str(directory)}
    trace = []
    for decision in decisions:
        blocked = ACCOUNTING["blocked_decision"](decision)
        if not blocked:
            require(isinstance(decision.get("selected"), dict) and not decision.get("blocked") and decision.get("dispatched") is not False, "uncompleted/blocked decision")
        if config == "Best" and not blocked:
            require(all(key in decision for key in ("engineInput", "advice", "policyRule", "estimates")), "missing original engine/advice/rule/estimates")
            require(isinstance(decision["estimates"], list) and decision["estimates"], "missing estimates")
        usage = by_sequence.get(decision["sequence"])
        require((usage is None) == blocked, "decision has missing or contradictory usage")
        if usage is not None:
            require(all(usage.get(k) == decision["selected"].get(k) for k in ("provider", "model", "effort")), "selected identity differs from usage")
        errors = []
        actual = usage["usd"] if usage is not None and usage.get("costFromProvider") is True and usage.get("costSource") == "provider" else None
        if usage is not None and actual is None:
            errors.append("Provider actual spend unknown; usd is normalized/catalog or unprovenanced.")
        if usage is not None and usage.get("stopReason") in ("error", "aborted"):
            errors.append("Recorded call failure retained; see original journal.")
        trace.append({"task_id": task, "configuration": config, "sequence": decision["sequence"],
                      "purpose": decision.get("purpose"), "decision": clean(decision),
                      "actualUsage": clean(usage), "dispatched": usage is not None, "providerActualUsd": actual,
                      "taskVerifierOutcome": outcome, "taskReceipt": clean(receipt),
                      "sources": sources, "errors": errors})
    files = {}
    for name, data in raw.items():
        if name == "result.json":
            safe = {k: result[k] for k in RESULT_FIELDS if k in result}
            files[name] = dump(clean(safe)).encode("utf-8")
        elif name.endswith(".jsonl"):
            files[name] = "".join(dump(clean(r)) for r in records).encode("utf-8")
        elif name.endswith(".json"):
            files[name] = dump(clean(parse(data.decode("utf-8-sig")))).encode("utf-8")
        else:
            files[name] = redact(data.decode("utf-8-sig", errors="replace")).encode("utf-8")
    return files, trace, {**execution, "task_id": task, "configuration": config, "trial_id": result["id"],
        "receipt_id": identity, "source_trial": str(directory), "reward": reward,
        "passed": reward == 1, "walltime_seconds": (end - start).total_seconds(),
        "agent_execution_seconds": agent_duration, "dispatched_calls": len(usages),
        "blocked_decisions": len(decisions) - len(admitted), "recorded_call_failures": [u["sequence"] for u in usages if u.get("stopReason") in ("error", "aborted")],
        "handoff_summary_calls": sum(d.get("purpose") == "handoff-summary" for d in decisions),
        "sources": sources}, sources["agent/trp2-receipts.jsonl"]["sha256"]

def snapshot_trial(directory, task, config):
    """Metadata-only preservation; never certify complete numeric evidence."""
    data, result_source = read_evidence(directory, "result.json")
    result = parse(data.decode("utf-8-sig"))
    require(isinstance(result, dict) and ACCOUNTING["matches_task_name"](result.get("task_name"), task), "result task_name differs from official ID")
    require(isinstance(result.get("id"), str) and result["id"], "missing trial ID")
    metadata = (result.get("agent_result") or {}).get("metadata") or {}
    require(metadata.get("configuration") in (None, config), "configuration metadata mismatch")
    sources = {"result.json": result_source}
    records, journal_hash = [], None
    try:
        journal, source = read_evidence(directory, "agent/trp2-receipts.jsonl")
    except (FileNotFoundError, ValueError) as exc:
        # A missing journal can be preserved; unsafe paths and symlinks cannot.
        if isinstance(exc, ValueError) and not str(exc).startswith("missing evidence:"):
            raise
    else:
        records = [parse(line) for line in journal.decode("utf-8-sig").splitlines() if line.strip()]
        require(all(isinstance(r, dict) for r in records), "invalid journal objects")
        sources["agent/trp2-receipts.jsonl"] = source
        journal_hash = source["sha256"]
    identities = {r.get("id") for r in records}
    receipt_id = next(iter(identities)) if len(identities) == 1 else None
    require(all("configuration" not in r or r["configuration"] == config for r in records), "journal configuration mismatch")
    reward = ((result.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    valid = result.get("reward_valid") is True and type(reward) in (int, float) and reward in (0, 1)
    retained = ACCOUNTING["retained_metered_failure"](result, records, config)
    execution = ACCOUNTING["execution_fields"](result, records, retained)
    usages = [r for r in records if r.get("type") == "usage"]
    decisions = [r for r in records if r.get("type") == "decision"]
    issues = []
    if not records:
        issues.append("Missing receipt journal; usage and dispatch unknown.")
    if not valid:
        issues.append("Missing/invalid verifier outcome; passed remains null.")
    if execution["execution_status"] != "succeeded":
        issues.append("Agent execution failed or is unknown; original failure metadata retained.")
    if any(ACCOUNTING["accounting_usage"](u).get("evidence_issue") for u in usages):
        issues.append("Unknown provider usage/cost; raw zero placeholders are not measured zero.")
    issues.append("Preservation snapshot only; strict numeric comparison completeness is not certified.")
    agent_duration = ACCOUNTING["phase_duration"](result, lambda condition, message: issues.append(message) if not condition else None)
    walltime = None
    try:
        start, end = [datetime.fromisoformat(result[k].replace("Z", "+00:00")) for k in ("started_at", "finished_at")]
        duration = (end - start).total_seconds()
        if number(duration):
            walltime = duration
        else:
            issues.append("Invalid trial duration.")
    except (KeyError, ValueError, TypeError, AttributeError):
        issues.append("Missing/invalid trial timestamps.")
    outcome = {**execution, "reward": reward if valid else None, "reward_valid": valid,
               "passed": reward == 1 if valid else None, "verifier_result": clean(result.get("verifier_result"))}
    trace = []
    for decision in decisions:
        matched = [u for u in usages if u.get("sequence") == decision.get("sequence")]
        usage = matched[0] if len(matched) == 1 else None
        blocked = ACCOUNTING["blocked_decision"](decision) and not matched
        trace.append({"task_id": task, "configuration": config, "sequence": decision.get("sequence"),
                      "decision": clean(decision), "actualUsage": clean(ACCOUNTING["accounting_usage"](usage)) if usage is not None else None,
                      "dispatched": True if usage is not None else False if blocked else None,
                      "providerActualUsd": usage.get("usd") if usage is not None and usage.get("measured") is True and usage.get("costSource") == "provider" and usage.get("costFromProvider") is True else None,
                      "taskVerifierOutcome": outcome, "evidence_mode": "incomplete-evidence-snapshot",
                      "evidence_complete": False, "evidence_issues": issues, "sources": sources})
    files = {"result.json": dump(clean({k: result[k] for k in RESULT_FIELDS if k in result})).encode("utf-8")}
    if journal_hash is not None:
        files["agent/trp2-receipts.jsonl"] = "".join(dump(clean(r)) for r in records).encode("utf-8")
    info = {**execution, **outcome, "task_id": task, "configuration": config, "trial_id": result["id"],
            "receipt_id": receipt_id, "source_trial": str(directory), "sources": sources,
            "evidence_mode": "incomplete-evidence-snapshot", "evidence_complete": False,
            "evidence_issues": issues, "usage_records": len(usages) if journal_hash is not None else None,
            "walltime_seconds": walltime, "agent_execution_seconds": agent_duration,
            "timing_note": "Full trial includes setup and verification; setup/cache differences do not establish routing speed improvements.",
            "unknown_usage_records": sum(ACCOUNTING["accounting_usage"](u).get("evidence_issue") is not None for u in usages) if journal_hash is not None else None,
            "total_cost_usd_actual": None, "total_tokens": None}
    files["evidence-usage.jsonl"] = "".join(dump(clean(row)) for row in trace).encode("utf-8")
    info["journal_complete"] = bool(records) and records[-1].get("type") == "task_receipt"
    if records and not info["journal_complete"]:
        issues.append("Journal is an observed prefix without a final receipt; whole-run usage is not certified.")
    for name in ("verifier/reward.txt", "verifier/test-stdout.txt", "verifier/test-stderr.txt", "agent/recovery-provenance.json"):
        if not (directory / name).is_file():
            continue
        data, source = read_evidence(directory, name)
        sources[name] = source
        if name.endswith(".json"):
            preserved = parse(data.decode("utf-8-sig"))
            files[name] = dump(clean(preserved)).encode("utf-8")
            if name == "agent/recovery-provenance.json":
                info["recovered_journal"] = True
                issues.append("Journal was recovered from a read-only checkpoint; see recovery-provenance.json.")
        else:
            files[name] = redact(data.decode("utf-8-sig", errors="replace")).encode("utf-8")
    files["evidence-snapshot.json"] = dump(clean(info)).encode("utf-8")
    return files, trace, info, journal_hash


def prepare(manifest, output, allow_incomplete_evidence=False):
    heldout = ROOT / "HELDOUT.md"
    ids = identifiers(heldout)
    content = manifest.read_bytes()
    entries = list(manifest_entries(parse(content.decode("utf-8-sig")), ids))
    planned, index, errors = {}, [], []
    seen_paths, seen_ids, seen_receipts, seen_hashes = set(), set(), set(), set()
    for task, config, relative in entries:
        directory = (manifest.parent / relative).resolve()
        try:
            require(directory not in seen_paths, "reused trial directory")
            seen_paths.add(directory)
            files, trace, info, journal_hash = (snapshot_trial if allow_incomplete_evidence else trial)(directory, task, config)
            for value, seen, name in ((info["trial_id"], seen_ids, "trial ID"),
                                      (info["receipt_id"], seen_receipts, "receipt ID"),
                                      (journal_hash, seen_hashes, "journal content")):
                if value is None:
                    continue
                require(value not in seen, "reused " + name)
                seen.add(value)
            for name, data in files.items():
                planned[Path("runs") / config / task / name] = data
            if config == "Best":
                for row in trace:
                    row["manifestSource"] = {"path": str(manifest), "sha256": sha(content)}
                    row["officialIdsSource"] = {"path": str(heldout), "sha256": sha(heldout.read_bytes())}
                planned[Path("traces") / (task + ".jsonl")] = "".join(dump(row) for row in trace).encode("utf-8")
            info["exports"] = {(Path("runs") / config / task / name).as_posix(): sha(data) for name, data in files.items()}
            index.append(info)
        except (ValueError, OSError, TypeError, KeyError, UnicodeError, OverflowError) as exc:
            errors.append({"task_id": task, "configuration": config, "source_trial": str(directory),
                           "status": "invalid", "error": redact(str(exc)), "actualUsage": None, "taskVerifierOutcome": None})
    if errors:
        return {}, {"status": "invalid", "errors": errors, "validated_pairs": len(index), "required_pairs": 15}
    require(len(index) == 15, "require all 15 pairs")
    export_index = {"status": "preserved-incomplete-evidence" if allow_incomplete_evidence else "validated",
        "evidence_mode": "incomplete-evidence-snapshot" if allow_incomplete_evidence else "strict",
        "evidence_complete": False if allow_incomplete_evidence else True, "pairs": index,
        "manifest": {"path": str(manifest), "sha256": sha(content)},
        "official_ids": {"path": str(heldout), "sha256": sha(heldout.read_bytes())},
        "sanitization": "Allowlisted evidence only; config/env/auth excluded, result config omitted, text patterns redacted. Parent credential audit required.",
        "snapshot_policy": "With --allow-incomplete-evidence only allowlisted result/journal metadata are preserved. Failed and unknown outcomes and usage remain explicit; this is not a completed numeric comparison.",
        "selection": "All 15 manifested attempts are preserved with explicit evidence gaps; no replacement or reruns." if allow_incomplete_evidence else "Only the 15 explicitly manifested trials are exported, including reward-0 trials and the explicitly recognized fully metered plugin summary failure. Other execution failures and unknown usage are rejected. Other attempts remain at their original paths; no discovery, replacement or reruns performed."}
    planned[Path("runs") / "export-index.json"] = dump(export_index).encode("utf-8")
    protected = [manifest, heldout] + list(seen_paths)
    for relative in planned:
        destination = output / relative
        resolved = destination.resolve()
        require(resolved.is_relative_to(output), "output escapes root")
        require(not destination.exists() and not destination.is_symlink(), "refusing existing destination: " + str(relative))
        require(not any(resolved == p or resolved.is_relative_to(p) for p in protected), "output overlaps source evidence")
    return planned, {"status": "validated", "pairs": 15, "files": len(planned),
                     "output": str(output), "failed_verifier_pairs": sum(i["passed"] is False for i in index),
                     "unknown_verifier_pairs": sum(i["passed"] is None for i in index),
                     "evidence_mode": "incomplete-evidence-snapshot" if allow_incomplete_evidence else "strict",
                     "evidence_complete": not allow_incomplete_evidence}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--allow-incomplete-evidence", action="store_true", help="Preserve all 15 attempted trials as a labelled metadata snapshot; does not certify numeric completeness")
    parser.add_argument("--write", action="store_true", help="write only after all 15 pairs pass validation; otherwise dry-run")
    args = parser.parse_args(argv)
    try:
        planned, report = prepare(args.manifest.resolve(), args.output.resolve(), args.allow_incomplete_evidence)
        if report["status"] == "invalid":
            print(dump(report), end="")
            return 1
        if args.write:
            for relative, data in planned.items():
                destination = args.output.resolve() / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as handle:
                    handle.write(data)
            report["status"] = "exported"
        else:
            report["status"] = "dry-run"
        print(dump(report), end="")
        return 0
    except (ValueError, OSError, TypeError, KeyError, UnicodeError, OverflowError) as exc:
        print(dump({"status": "invalid", "error": redact(str(exc))}), end="")
        return 1

if __name__ == "__main__":
    sys.exit(main())

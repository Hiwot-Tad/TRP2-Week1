"""Synthetic accounting fixtures only: no Harbor/provider runs or evidence writes."""
import copy
import io
import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
MODULE = runpy.run_path(str(ROOT / "scripts" / "summarize-results.py"))
ANALYZE = MODULE["analyze_trial"]
SUMMARIZE = MODULE["summarize"]
MAIN = MODULE["main"]


def fixture(task="synthetic-task", identity="synthetic-session", configuration="A"):
    """Explicit artificial inputs; never persisted as benchmark records."""
    model = {"provider": "test", "model": "fake", "effort": "off"}
    result = {
        "schema_version": 1, "id": identity + "-trial", "task_name": task,
        "exception_info": None, "reward_valid": True,
        "verifier_result": {"rewards": {"reward": 1}},
        "started_at": "2026-01-01T00:00:00Z", "finished_at": "2026-01-01T00:00:04Z",
        "agent_result": {"n_input_tokens": 100, "n_cache_tokens": 30, "n_output_tokens": 10,
                         "cost_usd": 1.0, "metadata": {"exit_code": 0, "configuration": configuration,
                         "plugin_loaded": configuration == "Best", "observer_loaded": configuration in ("A", "B"), "usage_records": 1}},
    }
    records = [
        {"type": "task_start", "id": identity, "configuration": configuration},
        {"type": "decision", "id": identity, "sequence": 1, "selected": model},
        {"type": "usage", "id": identity, "sequence": 1, **model, "stopReason": "stop",
         "input": 50, "cacheRead": 30, "cacheWrite": 20, "output": 10, "totalTokens": 110,
         "usd": 1.0, "costSource": "provider", "costFromProvider": True,
         "costBucketsUsd": {"input": 0.2, "cacheRead": 0.1, "cacheWrite": 0.3, "output": 0.4},
         "costBucketsSource": "provider",
         "measured": True, "modelMatches": True, "elapsedMs": 250},
        {"type": "task_receipt", "id": identity, "unknownUsage": 0, "completed": 1,
         "successful": 1, "decisions": 1, "actualUsd": 1.0},
    ]
    return result, records


def modern_fixture(source="provider"):
    result, records = fixture()
    usage, ending = records[2], records[-1]
    usage["normalizedCost"] = usage.pop("costBucketsUsd")
    usage.pop("costBucketsSource")
    usage.update(costSource=source, costFromProvider={"provider": True, "catalog": False, "unknown": None}[source])
    ending.update(normalizedUsd=usage["usd"], actualUsd=usage["usd"] if source == "provider" else None,
                  normalizedCost=copy.deepcopy(usage["normalizedCost"]), providerModelSwitches=0,
                  effortChanges=0, pinnedACounterfactualUsd=None)
    result["agent_result"]["cost_usd"] = ending["actualUsd"]
    return result, records


def evidence_text(result, records):
    return {"result.json": json.dumps(result), "trp2-receipts.jsonl": "\n".join(json.dumps(r) for r in records)}


def pricing_fixture(rates=None):
    """Synthetic rates for a fake model, never external billing evidence."""
    rates = rates or {k: 0 for k in MODULE["TOKENS"]}
    return {"schema_version": 1, "version": "synthetic-test-v1", "models": {"test/fake": {
        "effectiveUsdPerMillion": rates, "listUsdPerMillion": {k: v * 2 for k, v in rates.items()},
        "effectiveBasis": "user-declared-free-tier", "references": ["https://example.com/synthetic-pricing"],
        "verifiedBilling": False}}}


class ResultsTests(unittest.TestCase):
    def analyze(self, result=None, records=None, configuration="A", pricing=None, allow_incomplete_evidence=False):
        base_result, base_records = fixture(configuration=configuration)
        files = evidence_text(result if result is not None else base_result, records if records is not None else base_records)
        with patch.object(Path, "read_text", lambda path, **kwargs: files[path.name]), patch.object(Path, "read_bytes", lambda path: files[path.name].encode()):
            return ANALYZE(Path("synthetic-trial"), "synthetic-task", configuration, pricing, allow_incomplete_evidence)

    def test_configured_zero_rates_complete_without_provider_money(self):
        result, records = modern_fixture("catalog")
        report = self.analyze(result, records, pricing=MODULE["validate_pricing"](pricing_fixture()))
        self.assertTrue(report["complete"], report["errors"])
        self.assertIsNone(report["total_cost_usd_actual"])
        self.assertTrue(all(v is None for v in report["cost_buckets_usd_actual"].values()))
        self.assertEqual(report["total_cost_usd_computed_effective"], 0)
        self.assertEqual(report["cost_per_passed_usd_computed_effective"], 0)
        self.assertEqual(report["catalog_estimate_usd_known_subtotal"], 1)
        self.assertEqual(report["cost_basis"], MODULE["EFFECTIVE_BASIS"])
        self.assertEqual(report["pricing_models"]["test/fake"]["verifiedBilling"], False)

    def test_configured_nonzero_bucket_formulas_and_list_rates(self):
        result, records = modern_fixture("catalog")
        pricing = MODULE["validate_pricing"](pricing_fixture({"input": 2, "cacheRead": 0.5, "cacheWrite": 3, "output": 5}))
        report = self.analyze(result, records, pricing=pricing)
        self.assertTrue(report["complete"], report["errors"])
        expected = {"input": 0.0001, "cacheRead": 0.000015, "cacheWrite": 0.00006, "output": 0.00005}
        for key, value in expected.items():
            self.assertAlmostEqual(report["cost_buckets_usd_computed_effective"][key], value)
            self.assertAlmostEqual(report["cost_buckets_usd_computed_list"][key], value * 2)
        self.assertAlmostEqual(report["total_cost_usd_computed_effective"], 0.000225)
        self.assertAlmostEqual(report["uncached_input_cost_usd_computed_effective"], 0.00016)
        self.assertAlmostEqual(report["cached_input_cost_usd_computed_effective"], 0.000015)
        self.assertAlmostEqual(report["cost_per_passed_usd_computed_list"], 0.00045)
        result["verifier_result"]["rewards"]["reward"] = 0
        report = self.analyze(result, records, pricing=pricing)
        self.assertTrue(report["complete"])
        self.assertIsNone(report["cost_per_passed_usd_computed_effective"])

    def test_pricing_does_not_replace_unknown_tokens_or_model_coverage(self):
        result, records = modern_fixture("catalog")
        pricing = MODULE["validate_pricing"](pricing_fixture())
        records[2]["input"] = None
        report = self.analyze(result, records, pricing=pricing)
        self.assertFalse(report["complete"])
        self.assertIsNone(report["total_cost_usd_computed_effective"])
        result, records = modern_fixture("catalog")
        pricing["models"]["other/model"] = pricing["models"].pop("test/fake")
        report = self.analyze(result, records, pricing=pricing)
        self.assertFalse(report["complete"])
        self.assertTrue(any("pricing missing model test/fake" in e for e in report["errors"]))

    def test_pricing_accepts_known_tokens_without_sdk_dollar_amounts(self):
        result, records = modern_fixture("unknown")
        records[2].update(usd=None, measured=False, normalizedCost={k: None for k in MODULE["TOKENS"]})
        records[-1].update(actualUsd=None, normalizedUsd=None, unknownUsage=1,
                           normalizedCost={k: None for k in MODULE["TOKENS"]})
        report = self.analyze(result, records, pricing=MODULE["validate_pricing"](pricing_fixture()))
        self.assertTrue(report["complete"], report["errors"])
        self.assertEqual(report["total_cost_usd_computed_effective"], 0)
        self.assertIsNone(report["normalized_usd"])
        self.assertIsNone(report["total_cost_usd_actual"])
        self.assertTrue(report["warnings"])

    def test_pricing_validation_rejects_invalid_or_unattributed_rates(self):
        for field, value in (("effectiveUsdPerMillion", {"input": 0}), ("listUsdPerMillion", {k: -1 for k in MODULE["TOKENS"]}),
                             ("verifiedBilling", True), ("effectiveBasis", "inferred-free"), ("references", [])):
            with self.subTest(field=field):
                document = pricing_fixture()
                document["models"]["test/fake"][field] = value
                with self.assertRaises(ValueError):
                    MODULE["validate_pricing"](document)
        for value in (float("nan"), float("inf"), True, None):
            document = pricing_fixture()
            document["models"]["test/fake"]["effectiveUsdPerMillion"]["input"] = value
            with self.assertRaises(ValueError):
                MODULE["validate_pricing"](document)
        document = pricing_fixture()
        document.pop("version")
        with self.assertRaises(ValueError):
            MODULE["validate_pricing"](document)

    def test_pricing_never_overwrites_provider_or_catalog_observations(self):
        result, records = modern_fixture()
        report = self.analyze(result, records, pricing=MODULE["validate_pricing"](pricing_fixture()))
        self.assertTrue(report["complete"], report["errors"])
        self.assertEqual(report["total_cost_usd_actual"], 1)
        self.assertEqual(report["provider_reported_usd_known_subtotal"], 1)
        self.assertEqual(report["normalized_usd"], 1)
        self.assertEqual(report["total_cost_usd_computed_effective"], 0)

    def test_pricing_cli_full_manifest_markdown_and_no_pricing_fallback(self):
        _, files = self.build_manifest()
        for path in list(files):
            if path.endswith("result.json"):
                result = json.loads(files[path])
                result["agent_result"]["cost_usd"] = None
                files[path] = json.dumps(result)
            elif path.endswith("jsonl"):
                records = [json.loads(line) for line in files[path].splitlines()]
                records[2].update(costSource="catalog", costFromProvider=False)
                records[2].pop("costBucketsSource")
                files[path] = "\n".join(json.dumps(r) for r in records)
        files[str((ROOT / "pricing.json").resolve())] = json.dumps(pricing_fixture())
        readers = self.mocked_reads(files)
        with readers[0], readers[1], patch.object(Path, "write_text") as write, patch("sys.stdout", new_callable=io.StringIO) as stdout:
            args = [str(ROOT / "manifest.json"), "--pricing", str(ROOT / "pricing.json")]
            self.assertEqual(MAIN([*args, "--validate-only"]), 0)
            report = json.loads(stdout.getvalue())
            self.assertTrue(report["complete"])
            self.assertEqual(report["pricing"]["document"]["version"], "synthetic-test-v1")
            self.assertEqual(len(report["pricing"]["sha256"]), 64)
            for row in report["configurations"].values():
                self.assertEqual(row["total_cost_usd_computed_effective"], 0)
                self.assertIsNone(row["total_cost_usd_actual"])
            write.assert_not_called()
            self.assertEqual(MAIN([*args, "--markdown", "synthetic.md"]), 0)
            text = write.call_args.args[0]
            self.assertIn("Configured effective USD", text)
            self.assertIn("billing not independently audited", text)
            write.reset_mock()
            self.assertEqual(MAIN([str(ROOT / "manifest.json"), "--validate-only"]), 1)
            write.assert_not_called()

    def test_complete_explicit_costs_and_formulas(self):
        report = self.analyze()
        self.assertTrue(report["complete"], report["errors"])
        self.assertEqual(report["passes"], 1)
        self.assertEqual(report["cost_per_passed_usd_actual"], 1)
        self.assertEqual(report["cache_hit_rate"], 0.3)
        self.assertEqual(report["uncached_input_cost_usd_actual"], 0.5)
        self.assertEqual(report["cached_input_cost_usd_actual"], 0.1)
        self.assertEqual(report["median_call_elapsed_ms"], 250)
        self.assertEqual(report["walltime_seconds"], 4)

    def test_configuration_specific_observer_and_router_evidence(self):
        for config in MODULE["CONFIGS"]:
            with self.subTest(configuration=config):
                result, records = fixture(configuration=config)
                # Baselines have only selected identity, no engine/estimates.
                self.assertNotIn("estimates", records[1])
                report = self.analyze(result, records, config)
                self.assertTrue(report["complete"], report["errors"])
                self.assertEqual(report["configuration_evidence"]["metadata_configuration"], config)
                result["agent_result"]["metadata"]["plugin_loaded"] = config != "Best"
                self.assertFalse(self.analyze(result, records, config)["complete"])

    def test_configuration_must_match_metadata_and_receipts(self):
        for config in MODULE["CONFIGS"]:
            for field in ("metadata_missing", "metadata_mismatch", "start_mismatch", "ending_mismatch"):
                with self.subTest(configuration=config, field=field):
                    result, records = fixture(configuration=config)
                    if field == "metadata_missing":
                        result["agent_result"]["metadata"].pop("configuration")
                    elif field == "metadata_mismatch":
                        result["agent_result"]["metadata"]["configuration"] = "not-the-config"
                    elif field == "start_mismatch":
                        records[0]["configuration"] = "not-the-config"
                    else:
                        records[-1]["configuration"] = "not-the-config"
                    report = self.analyze(result, records, config)
                    self.assertTrue(any("configuration" in e for e in report["errors"]), report["errors"])

    def test_baseline_requires_observer_and_start_label(self):
        for config in ("A", "B"):
            result, records = fixture(configuration=config)
            result["agent_result"]["metadata"].pop("observer_loaded")
            self.assertFalse(self.analyze(result, records, config)["complete"])
            result, records = fixture(configuration=config)
            records[0].pop("configuration")
            self.assertFalse(self.analyze(result, records, config)["complete"])

    def test_task_failure_rejects_even_with_valid_harbor_reward(self):
        for failure in ("summary-failed", False, "", {}):
            with self.subTest(failure=failure):
                result, records = fixture()
                records[-1]["failure"] = failure
                report = self.analyze(result, records)
                self.assertFalse(report["complete"])
                self.assertIsNone(report["passed"])
        result, records = fixture()
        records[-1]["failure"] = None
        self.assertTrue(self.analyze(result, records)["complete"])
        records.insert(-1, {"type": "task_error", "id": "synthetic-session", "reason": "summary-failed"})
        report = self.analyze(result, records)
        self.assertFalse(report["complete"])
        self.assertIsNone(report["passed"])

    def test_handoff_summary_and_journal_events_preserve_all_usage(self):
        result, records = fixture(configuration="Best")
        decision, usage = copy.deepcopy(records[1:3])
        decision.update(sequence=2, purpose="handoff-summary")
        usage.update(sequence=2, elapsedMs=750)
        journal = [{"type": kind, "id": "synthetic-session"} for kind in ("entry_appended", "cache_reset")]
        records[3:3] = [decision, usage, *journal]
        records[-1].update(completed=2, successful=2, decisions=2, actualUsd=2, failure=None)
        agent = result["agent_result"]
        for key in ("n_input_tokens", "n_cache_tokens", "n_output_tokens", "cost_usd"):
            agent[key] *= 2
        agent["metadata"]["usage_records"] = 2
        report = self.analyze(result, records, "Best")
        self.assertTrue(report["complete"], report["errors"])
        self.assertEqual(report["calls"], 2)
        self.assertEqual(report["handoff_summary_calls"], 1)
        self.assertEqual(report["total_cost_usd_actual"], 2)
        self.assertEqual(report["tokens"]["output"], 20)
        self.assertEqual(report["median_call_elapsed_ms"], 500)
        self.assertEqual(report["switchcount"], 0)

    def test_missing_buckets_are_not_inferred_even_for_zero_price(self):
        result, records = fixture()
        records[2].pop("costBucketsUsd")
        records[2]["usd"] = records[-1]["actualUsd"] = result["agent_result"]["cost_usd"] = 0
        report = self.analyze(result, records)
        self.assertFalse(report["complete"])
        self.assertEqual(report["total_cost_usd_actual"], 0)
        self.assertIsNone(report["output_cost_usd_actual"])

    def test_catalog_is_never_actual(self):
        _, records = fixture()
        records[2].update(costSource="catalog", costFromProvider=False)
        report = self.analyze(records=records)
        self.assertFalse(report["complete"])
        self.assertIsNone(report["total_cost_usd_actual"])
        self.assertEqual(report["catalog_estimate_usd_known_subtotal"], 1)

    def test_unknown_usage_and_execution_errors(self):
        for changes in ({"measured": False}, {"input": None}, {"elapsedMs": None}, {"stopReason": "error"}, {"costFromProvider": False}, {"totalTokens": 1}):
            with self.subTest(changes=changes):
                _, records = fixture()
                records[2].update(changes)
                self.assertFalse(self.analyze(records=records)["complete"])

    def test_bucket_and_harbor_reconciliation(self):
        result, records = fixture()
        records[2]["costBucketsUsd"]["output"] = 9
        self.assertFalse(self.analyze(records=records)["complete"])
        result["agent_result"]["n_input_tokens"] = 1
        self.assertFalse(self.analyze(result=result)["complete"])

    def test_exception_and_failed_task_are_distinct(self):
        result, _ = fixture()
        result["verifier_result"]["rewards"]["reward"] = 0
        report = self.analyze(result=result)
        self.assertTrue(report["complete"])
        self.assertEqual(report["passes"], 0)
        self.assertIsNone(report["cost_per_passed_usd_actual"])
        result["exception_info"] = {"exception_type": "ProviderError"}
        self.assertFalse(self.analyze(result=result)["complete"])

    def test_duplicate_calls_and_unsettled_decisions(self):
        _, records = fixture()
        records.insert(3, copy.deepcopy(records[2]))
        self.assertFalse(self.analyze(records=records)["complete"])

    def test_usage_must_follow_its_decision(self):
        _, records = fixture()
        records[1], records[2] = records[2], records[1]
        self.assertFalse(self.analyze(records=records)["complete"])

    def test_switchcount_uses_completed_call_identity(self):
        result, records = fixture()
        decision, usage = copy.deepcopy(records[1:3])
        decision["sequence"] = usage["sequence"] = 2
        decision["selected"]["effort"] = usage["effort"] = "high"
        records[3:3] = [decision, usage]
        records[-1].update(completed=2, successful=2, decisions=2, actualUsd=2)
        agent = result["agent_result"]
        for key in ("n_input_tokens", "n_cache_tokens", "n_output_tokens", "cost_usd"):
            agent[key] *= 2
        agent["metadata"]["usage_records"] = 2
        report = self.analyze(result, records)
        self.assertTrue(report["complete"], report["errors"])
        self.assertEqual(report["switchcount"], 0)
        self.assertEqual(report["effort_changes"], 1)
        decision["selected"]["model"] = usage["model"] = "different-model"
        report = self.analyze(result, records)
        self.assertEqual(report["switchcount"], 1)
        self.assertEqual(report["effort_changes"], 1)
        _, records = fixture()
        records.insert(3, {"type": "usage_missing", "id": "synthetic-session", "sequence": 2})
        self.assertFalse(self.analyze(records=records)["complete"])

    def test_counterfactual_is_labeled_and_not_counted(self):
        _, records = fixture()
        records[-1]["pinnedAUsd"] = 77
        report = self.analyze(records=records)
        self.assertEqual(report["pinnedA_counterfactual_estimate_usd"], 77)
        self.assertEqual(report["total_cost_usd_actual"], 1)

    def test_new_catalog_null_actual_is_valid_reconciliation(self):
        result, records = modern_fixture("catalog")
        report = self.analyze(result, records)
        self.assertFalse(report["complete"])
        self.assertIsNone(report["total_cost_usd_actual"])
        self.assertEqual(report["normalized_usd"], 1)
        self.assertEqual(report["normalized_cost_buckets_usd_estimate"]["output"], 0.4)
        self.assertEqual(report["catalog_estimate_usd_known_subtotal"], 1)
        self.assertFalse(any("reconcile" in e for e in report["errors"]), report["errors"])
        self.assertTrue(any("actual cost unavailable" in e for e in report["errors"]))

    def test_new_unknown_usage_null_totals_reconcile(self):
        result, records = modern_fixture("unknown")
        records[2].update(usd=None, measured=False)
        records[-1].update(normalizedUsd=None, actualUsd=None, unknownUsage=1)
        report = self.analyze(result, records)
        self.assertFalse(report["complete"])
        self.assertIsNone(report["normalized_usd"])
        self.assertIsNone(report["total_cost_usd_actual"])
        self.assertFalse(any("actualUsd" in e or "normalizedUsd" in e for e in report["errors"]))

    def test_mixed_provider_and_catalog_is_normalized_only(self):
        result, records = modern_fixture()
        decision, usage = copy.deepcopy(records[1:3])
        decision["sequence"] = usage["sequence"] = 2
        usage.update(costSource="catalog", costFromProvider=False)
        records[3:3] = [decision, usage]
        ending = records[-1]
        ending.update(completed=2, successful=2, decisions=2, normalizedUsd=2, actualUsd=None)
        ending["normalizedCost"] = {k: v * 2 for k, v in ending["normalizedCost"].items()}
        agent = result["agent_result"]
        for key in ("n_input_tokens", "n_cache_tokens", "n_output_tokens"):
            agent[key] *= 2
        agent["cost_usd"] = None
        agent["metadata"]["usage_records"] = 2
        report = self.analyze(result, records)
        self.assertEqual(report["normalized_usd"], 2)
        self.assertIsNone(report["total_cost_usd_actual"])
        self.assertEqual(report["provider_reported_usd_known_subtotal"], 1)
        self.assertEqual(report["catalog_estimate_usd_known_subtotal"], 1)
        self.assertFalse(any("reconcile" in e for e in report["errors"]), report["errors"])

    def test_normalized_free_buckets_are_not_promoted_to_actual(self):
        result, records = modern_fixture()
        records[2]["usd"] = records[-1]["actualUsd"] = records[-1]["normalizedUsd"] = result["agent_result"]["cost_usd"] = 0
        records[2]["normalizedCost"] = records[-1]["normalizedCost"] = {k: 0 for k in MODULE["TOKENS"]}
        report = self.analyze(result, records)
        self.assertEqual(report["total_cost_usd_actual"], 0)
        self.assertTrue(all(v == 0 for v in report["normalized_cost_buckets_usd_estimate"].values()))
        self.assertTrue(all(v is None for v in report["cost_buckets_usd_actual"].values()))
        self.assertFalse(report["complete"])

    def test_normalized_and_provider_totals_reconcile_independently(self):
        result, records = modern_fixture()
        # Provider total may be discounted relative to Pi's calculated buckets.
        records[2]["usd"] = records[-1]["normalizedUsd"] = records[-1]["actualUsd"] = result["agent_result"]["cost_usd"] = 0.5
        report = self.analyze(result, records)
        self.assertEqual(report["total_cost_usd_actual"], 0.5)
        self.assertEqual(report["normalized_cost_buckets_usd_estimate"]["output"], 0.4)
        self.assertTrue(all(v is None for v in report["cost_buckets_usd_actual"].values()))
        self.assertFalse(any("reconcile" in e for e in report["errors"]), report["errors"])
        records[-1]["normalizedUsd"] = 99
        self.assertTrue(any("normalizedUsd does not reconcile" in e for e in self.analyze(result, records)["errors"]))

    def test_bucket_provenance_is_independent_of_provider_total(self):
        result, records = fixture()
        records[2].pop("costBucketsSource")
        report = self.analyze(result, records)
        self.assertFalse(report["complete"])
        self.assertEqual(report["total_cost_usd_actual"], 1)
        self.assertTrue(all(v is None for v in report["cost_buckets_usd_actual"].values()))
        self.assertEqual(report["normalized_cost_buckets_usd_estimate"]["input"], 0.2)

    def test_new_normalized_bucket_and_switch_reconciliation(self):
        result, records = modern_fixture()
        for key, value in (("normalizedCost", {"input": 99}), ("providerModelSwitches", 3), ("effortChanges", 1), ("actualUsd", None)):
            with self.subTest(key=key):
                modified = copy.deepcopy(records)
                modified[-1][key] = value
                self.assertTrue(any("reconcile" in e for e in self.analyze(result, modified)["errors"]))

    def test_legacy_mixed_sum_is_documented_not_trusted(self):
        result, records = fixture()
        records[2].update(costSource="catalog", costFromProvider=False)
        records[2].pop("costBucketsSource")
        report = self.analyze(result, records)
        self.assertIsNone(report["total_cost_usd_actual"])
        self.assertEqual(report["normalized_usd"], 1)
        self.assertTrue(any("Legacy" in warning for warning in report["warnings"]))
        self.assertFalse(any("mixed sum does not reconcile" in e for e in report["errors"]))

    def test_new_counterfactual_field_and_null(self):
        result, records = modern_fixture()
        report = self.analyze(result, records)
        self.assertFalse(any("pinnedA" in e for e in report["errors"]))
        records[-1]["pinnedACounterfactualUsd"] = 77
        self.assertEqual(self.analyze(result, records)["pinnedA_counterfactual_estimate_usd"], 77)

    def test_pooled_median_and_switches(self):
        one = self.analyze()
        two = copy.deepcopy(one)
        one["call_elapsed_ms"] = [1, 2, 100]
        two["call_elapsed_ms"] = [10]
        two["switchcount"] = 2
        report = MODULE["figures"]([one, two])
        self.assertEqual(report["median_call_elapsed_ms"], 6)
        self.assertEqual(report["switchcount"], 2)

    def test_exact_task_namespace_only(self):
        result, records = fixture()
        result["task_name"] = "swe-rebench/synthetic-task"
        self.assertTrue(self.analyze(result, records)["complete"])
        for name in ("other/synthetic-task", "swe-rebench/swe-rebench/synthetic-task",
                     "swe-rebench/../synthetic-task", "swe-rebench/synthetic-task ", "synthetic-task/extra"):
            result["task_name"] = name
            self.assertFalse(self.analyze(result, records)["complete"], name)

    def test_agent_execution_separate_from_walltime(self):
        result, records = fixture()
        result["agent_execution"] = {"started_at": "2026-01-01T00:00:01Z", "finished_at": "2026-01-01T00:00:03Z"}
        report = self.analyze(result, records)
        self.assertTrue(report["complete"], report["errors"])
        self.assertEqual(report["walltime_seconds"], 4)
        self.assertEqual(report["agent_execution_seconds"], 2)
        self.assertEqual(report["per_task_agent_execution_seconds"], {"synthetic-task": 2})
        result.pop("agent_execution")
        self.assertIsNone(self.analyze(result, records)["agent_execution_seconds"])
        for phase in ({}, {"started_at": "invalid", "finished_at": "invalid"},
                      {"started_at": "2026-01-01T00:00:03Z", "finished_at": "2026-01-01T00:00:01Z"},
                      {"started_at": "2025-12-31T23:59:59Z", "finished_at": "2026-01-01T00:00:03Z"}):
            result["agent_execution"] = phase
            self.assertFalse(self.analyze(result, records)["complete"])

    def blocked_fixture(self):
        result, records = fixture(configuration="Best")
        records.insert(1, {"type": "decision", "id": "synthetic-session", "sequence": 1,
                           "blocked": True, "dispatched": False, "selected": None,
                           "engineInput": {}, "advice": {}, "policyRule": "budget", "estimates": [{}]})
        records[2]["sequence"] = records[3]["sequence"] = 2
        records[2].update(engineInput={}, advice={}, policyRule="admit", estimates=[{}])
        records[-1]["decisions"] = 2
        result["verifier_result"]["rewards"]["reward"] = 0
        return result, records

    def test_timeout_prefix_is_not_whole_run_usage(self):
        result, records = fixture()
        records.pop()
        result["exception_info"] = {"exception_type": "RuntimeError", "exception_message": "Command timed out after 1800 seconds"}
        result["verifier_result"]["rewards"]["reward"] = 0
        report = self.analyze(result, records, pricing=pricing_fixture(), allow_incomplete_evidence=True)
        self.assertFalse(report["complete"])
        self.assertFalse(report["passed"])
        self.assertFalse(report["journal_complete"])
        self.assertEqual(report["recorded_calls"], 1)
        self.assertEqual(report["observed_response_tokens"]["output"], 10)
        self.assertIsNone(report["calls"])
        self.assertIsNone(report["tokens"]["output"])
        self.assertIsNone(report["cache_hit_rate"])
        self.assertIsNone(report["total_cost_usd_computed_effective"])
        self.assertIsNone(report["median_call_elapsed_ms"])

    def test_fully_metered_request_limit_keeps_true_verifier_outcome(self):
        for reward in (0, 1):
            result, records = fixture(configuration="Best")
            result["exception_info"] = {"exception_type": "RuntimeError", "exception_message": "Routed Pi exited with status 1"}
            result["agent_result"]["metadata"]["exit_code"] = 1
            result["verifier_result"]["rewards"]["reward"] = reward
            records.insert(-1, {"type": "decision", "id": "synthetic-session", "sequence": 2, "blocked": "request-limit"})
            records[-1]["decisions"] = 2
            report = self.analyze(result, records, "Best")
            self.assertTrue(report["complete"], report["errors"])
            self.assertEqual(report["passed"], reward == 1)
            self.assertEqual(report["calls"], 1)
            self.assertEqual(report["execution_status"], "failed")
            self.assertEqual(report["execution_failure_reason"], "request-limit")
            self.assertEqual(report["total_cost_usd_actual"], 1)

    def test_unsettled_attempt_cannot_become_known_whole_run_tokens(self):
        result, records = fixture()
        records.insert(-1, {"type": "decision", "id": "synthetic-session", "sequence": 2, "selected": records[1]["selected"]})
        records.insert(-1, {"type": "usage_missing", "id": "synthetic-session", "sequence": 2})
        records[-1].update(decisions=2, unknownUsage=1)
        report = self.analyze(result, records, pricing=pricing_fixture(), allow_incomplete_evidence=True)
        self.assertFalse(report["complete"])
        self.assertTrue(report["journal_complete"])
        self.assertFalse(report["response_sequence_complete"])
        self.assertEqual(report["recorded_calls"], 1)
        self.assertIsNone(report["tokens"]["input"])
        self.assertIsNone(report["calls"])
        self.assertIsNone(report["switchcount"])

    def test_actual_router_string_reasons_are_non_dispatched(self):
        blocked = MODULE["blocked_decision"]
        for reason in ("request-limit", "budget", "floor-or-unavailable", "invalid-engine-choice", "invalid-summary-route", "routing-state-unavailable"):
            self.assertTrue(blocked({"blocked": reason}))
            self.assertFalse(blocked({"blocked": reason, "dispatched": True}))
            self.assertFalse(blocked({"blocked": reason, "selected": {"model": "actual"}}))
        self.assertFalse(blocked({"blocked": "unknown-contract-value"}))

    def test_blocked_decision_has_no_usage_and_reward_zero_counts(self):
        result, records = self.blocked_fixture()
        report = self.analyze(result, records, "Best")
        self.assertTrue(report["complete"], report["errors"])
        self.assertFalse(report["passed"])
        self.assertEqual(report["calls"], 1)
        self.assertEqual(report["dispatched_calls"], 1)
        self.assertEqual(report["blocked_decisions"], 1)
        self.assertEqual(report["tokens"]["output"], 10)
        self.assertEqual(report["switchcount"], 0)
        self.assertEqual(report["total"], 1)
        for changes in ({"blocked": False}, {"dispatched": True}, {"selected": records[2]["selected"]}):
            bad = copy.deepcopy(records)
            bad[1].update(changes)
            self.assertFalse(self.analyze(result, bad, "Best")["complete"])

    def export_fixture(self, result, records, config="A"):
        exporter = runpy.run_path(str(ROOT / "scripts" / "export-runs.py"))
        raw = {"result.json": json.dumps(result).encode(),
               "agent/trp2-receipts.jsonl": "\n".join(json.dumps(r) for r in records).encode(),
               "verifier/reward.txt": str(result["verifier_result"]["rewards"]["reward"]).encode()}
        def read(directory, name):
            data = raw.get(name, b"synthetic log")
            return data, {"path": str(directory / name), "sha256": exporter["sha"](data)}
        with patch.dict(exporter["trial"].__globals__, read_evidence=read), patch.object(Path, "exists", return_value=False):
            return exporter["trial"](Path("synthetic-trial"), "synthetic-task", config)

    def test_export_baseline_namespace_reward_zero_and_phase(self):
        result, records = fixture()
        result["task_name"] = "swe-rebench/synthetic-task"
        result["verifier_result"]["rewards"]["reward"] = 0
        result["agent_execution"] = {"started_at": "2026-01-01T00:00:01Z", "finished_at": "2026-01-01T00:00:03Z"}
        files, trace, info, _ = self.export_fixture(result, records)
        self.assertFalse(info["passed"])
        self.assertEqual(info["walltime_seconds"], 4)
        self.assertEqual(info["agent_execution_seconds"], 2)
        self.assertEqual(json.loads(files["result.json"])["agent_execution"], result["agent_execution"])
        self.assertTrue(trace[0]["dispatched"])
        result["task_name"] = "wrong/synthetic-task"
        with self.assertRaisesRegex(ValueError, "official ID"):
            self.export_fixture(result, records)

    def test_export_blocked_null_usage_and_dispatch_count(self):
        result, records = self.blocked_fixture()
        _, trace, info, _ = self.export_fixture(result, records, "Best")
        self.assertIsNone(trace[0]["actualUsage"])
        self.assertIsNone(trace[0]["providerActualUsd"])
        self.assertFalse(trace[0]["dispatched"])
        self.assertTrue(trace[1]["dispatched"])
        self.assertEqual(info["blocked_decisions"], 1)
        self.assertEqual(info["dispatched_calls"], 1)
        self.assertFalse(info["passed"])
        records[1]["dispatched"] = True
        with self.assertRaises(ValueError):
            self.export_fixture(result, records, "Best")

    def test_export_rejects_errors_unknown_usage_and_reordered_journal(self):
        for change in ("provider", "unknown", "order", "failure", "mismatch", "blocked_usage"):
            with self.subTest(change=change):
                result, records = fixture()
                if change == "provider":
                    records[2]["stopReason"] = "error"
                elif change == "unknown":
                    records[2]["input"] = None
                elif change == "order":
                    records[1], records[2] = records[2], records[1]
                elif change == "failure":
                    records[-1]["failure"] = False
                elif change == "mismatch":
                    result["agent_result"]["n_input_tokens"] = 0
                else:
                    records[1].update(blocked=True, selected=None, dispatched=False)
                with self.assertRaises(ValueError):
                    self.export_fixture(result, records)

    def test_export_full_matrix_dry_run_retains_reward_zero(self):
        exporter = runpy.run_path(str(ROOT / "scripts" / "export-runs.py"))
        manifest, files = self.build_manifest()
        original = Path.read_bytes
        def read_bytes(path):
            if path.name == "HELDOUT.md":
                return original(path)
            return files["manifest.json" if path.name == "manifest.json" else str(path.resolve())].encode()
        def read_evidence(directory, name):
            if name == "result.json":
                result = json.loads(files[str((directory / name).resolve())])
                result["task_name"] = "swe-rebench/" + result["task_name"]
                result["verifier_result"]["rewards"]["reward"] = 0
                data = json.dumps(result).encode()
            elif name == "agent/trp2-receipts.jsonl":
                records = [json.loads(line) for line in files[str((directory / name).resolve())].splitlines()]
                if records[0]["configuration"] == "Best":
                    records[1].update(engineInput={}, advice={}, policyRule="synthetic", estimates=[{}])
                data = "\n".join(json.dumps(r) for r in records).encode()
            elif name == "verifier/reward.txt":
                data = b"0"
            else:
                data = b"synthetic log"
            return data, {"path": str(directory / name), "sha256": exporter["sha"](data)}
        with patch.object(Path, "read_bytes", read_bytes), patch.object(Path, "exists", return_value=False), patch.object(Path, "is_symlink", return_value=False), patch.dict(exporter["prepare"].__globals__, read_evidence=read_evidence):
            planned, report = exporter["prepare"]((ROOT / "manifest.json").resolve(), (ROOT / "synthetic-export").resolve())
            snapshots, snapshot_report = exporter["prepare"]((ROOT / "manifest.json").resolve(), (ROOT / "synthetic-export").resolve(), True)
            self.assertEqual(snapshot_report["pairs"], 15)
            self.assertEqual(snapshot_report["failed_verifier_pairs"], 15)
            self.assertFalse(snapshot_report["evidence_complete"])
            snapshot_index = json.loads(snapshots[Path("runs/export-index.json")])
            self.assertEqual(snapshot_index["status"], "preserved-incomplete-evidence")
            self.assertEqual(len([p for p in snapshots if p.name == "evidence-snapshot.json"]), 15)
        self.assertEqual(report["status"], "validated", report)
        self.assertEqual(report["pairs"], 15)
        self.assertEqual(report["failed_verifier_pairs"], 15)
        self.assertEqual(len([p for p in planned if p.parts[0] == "traces"]), 5)

    def summary_failure_fixture(self):
        result, records = fixture(configuration="Best")
        decision, usage = copy.deepcopy(records[1:3])
        decision.update(sequence=2, purpose="handoff-summary", reason="native-provider-handoff-summary")
        decision["selected"]["output"] = 2048
        usage.update(sequence=2, stopReason="length", output=2048, totalTokens=2148)
        for d in (records[1], decision):
            d.update(engineInput={}, advice={}, policyRule="synthetic", estimates=[{}])
        records[3:3] = [decision, usage, {"type": "task_error", "id": "synthetic-session", "reason": MODULE["SUMMARY_FAILURE"]}]
        records[-1].update(completed=2, successful=2, decisions=2, actualUsd=2, failure=MODULE["SUMMARY_FAILURE"])
        result["agent_result"].update(n_input_tokens=200, n_cache_tokens=60, n_output_tokens=2058, cost_usd=2)
        result["agent_result"]["metadata"].update(exit_code=1, usage_records=2)
        result["exception_info"] = {"exception_type": "RuntimeError", "exception_message": "Routed Pi exited with status 1"}
        result["verifier_result"]["rewards"]["reward"] = 0
        return result, records

    def test_metered_plugin_summary_failure_counts_and_keeps_costs(self):
        result, records = self.summary_failure_fixture()
        report = self.analyze(result, records, "Best", pricing_fixture())
        self.assertTrue(report["complete"], report["errors"])
        self.assertFalse(report["passed"])
        self.assertEqual(report["execution_status"], "failed")
        self.assertEqual(report["execution_exit_code"], 1)
        self.assertEqual(report["execution_failure_reason"], MODULE["SUMMARY_FAILURE"])
        self.assertTrue(report["retained_agent_runtime_failure"])
        self.assertEqual(report["calls"], 2)
        self.assertEqual(report["handoff_summary_calls"], 1)
        self.assertEqual(report["total_cost_usd_actual"], 2)
        self.assertEqual(report["tokens"]["output"], 2058)
        self.assertEqual(report["total_cost_usd_computed_effective"], 0)
        combined = MODULE["figures"]([self.analyze(), report])
        self.assertEqual((combined["passes"], combined["total"], combined["calls"]), (1, 2, 3))
        self.assertEqual(combined["cost_per_passed_usd_actual"], 3)
        files, trace, info, _ = self.export_fixture(result, records, "Best")
        self.assertFalse(info["passed"])
        self.assertEqual(info["execution_status"], "failed")
        self.assertEqual(len(trace), 2)
        self.assertEqual(sum(r["providerActualUsd"] for r in trace), 2)
        self.assertEqual(json.loads(files["result.json"])["exception_info"], result["exception_info"])

    def test_summary_failure_exception_does_not_admit_other_failures(self):
        for change in ("reward", "unknown", "provider", "cap", "purpose", "reason", "exit", "exception", "tokens", "missing", "order"):
            with self.subTest(change=change):
                result, records = self.summary_failure_fixture()
                if change == "reward": result["verifier_result"]["rewards"]["reward"] = 1
                elif change == "unknown": records[-1]["unknownUsage"] = 1
                elif change == "provider": records[4].update(measured=False, stopReason="error")
                elif change == "cap": records[4]["output"] = 20
                elif change == "purpose": records[3]["purpose"] = "work"
                elif change == "reason": records[5]["reason"] = "provider-failed"
                elif change == "exit": result["agent_result"]["metadata"]["exit_code"] = 2
                elif change == "exception": result["exception_info"]["exception_type"] = "SetupError"
                elif change == "tokens": result["agent_result"]["n_input_tokens"] = 0
                elif change == "missing": records.pop(4)
                else: records[4], records[5] = records[5], records[4]
                self.assertFalse(self.analyze(result, records, "Best", pricing_fixture())["complete"])
                with self.assertRaises(ValueError): self.export_fixture(result, records, "Best")

    def provider_failure_fixture(self):
        result, records = fixture()
        decision, usage = copy.deepcopy(records[1:3])
        decision["sequence"] = usage["sequence"] = 2
        usage.update(measured=False, stopReason="error", usd=0, costSource="unknown", costFromProvider=None,
                     **{k: 0 for k in (*MODULE["TOKENS"], "totalTokens")})
        usage["normalizedCost"] = {k: 0 for k in MODULE["TOKENS"]}
        usage.pop("costBucketsSource")
        records[3:3] = [decision, usage]
        records[-1].update(completed=2, decisions=2, unknownUsage=1)
        result["agent_result"]["metadata"].update(exit_code=1, usage_records=2)
        result["verifier_result"]["rewards"]["reward"] = 0
        result["exception_info"] = {"exception_type": "RuntimeError", "exception_message": "Routed Pi exited with status 1"}
        return result, records

    def test_provider_zero_placeholders_stay_unknown_in_snapshot_summary(self):
        result, records = self.provider_failure_fixture()
        strict = self.analyze(result, records, pricing=pricing_fixture())
        self.assertFalse(strict["complete"])
        self.assertIsNone(strict["passed"])
        report = self.analyze(result, records, pricing=pricing_fixture(), allow_incomplete_evidence=True)
        self.assertFalse(report["complete"])
        self.assertFalse(report["passed"])
        self.assertEqual(report["total"], 1)
        self.assertEqual(report["passes"], 0)
        self.assertEqual(report["evidence_mode"], "incomplete-evidence-snapshot")
        self.assertEqual(report["execution_status"], "failed")
        self.assertEqual(report["unknown_usage_records"], 1)
        self.assertTrue(all(v is None for v in report["tokens"].values()))
        self.assertIsNone(report["total_cost_usd_computed_effective"])
        self.assertIsNone(report["total_cost_usd_actual"])
        self.assertIsNone(report["normalized_usd"])

    def test_snapshot_exports_failed_provider_and_preserves_raw_journal(self):
        exporter = runpy.run_path(str(ROOT / "scripts" / "export-runs.py"))
        result, records = self.provider_failure_fixture()
        raw = {"result.json": json.dumps(result).encode(), "agent/trp2-receipts.jsonl": "\n".join(json.dumps(r) for r in records).encode()}
        def read(directory, name):
            self.assertIn(name, raw)
            data = raw[name]
            return data, {"path": str(directory / name), "sha256": exporter["sha"](data)}
        with patch.dict(exporter["snapshot_trial"].__globals__, read_evidence=read):
            files, trace, info, _ = exporter["snapshot_trial"](Path("synthetic-trial"), "synthetic-task", "A")
        self.assertFalse(info["passed"])
        self.assertFalse(info["evidence_complete"])
        self.assertEqual(info["unknown_usage_records"], 1)
        self.assertTrue(trace[-1]["dispatched"])
        self.assertIsNone(trace[-1]["actualUsage"]["input"])
        self.assertIsNone(trace[-1]["actualUsage"]["usd"])
        self.assertIsNone(info["total_cost_usd_actual"])
        saved = [json.loads(line) for line in files["agent/trp2-receipts.jsonl"].splitlines()]
        self.assertEqual(saved[-2]["input"], 0)
        self.assertFalse(saved[-2]["measured"])
        self.assertIn("evidence-snapshot.json", files)
        derived = [json.loads(line) for line in files["evidence-usage.jsonl"].splitlines()]
        self.assertIsNone(derived[-1]["actualUsage"]["usd"])

    def test_snapshot_missing_journal_has_no_invented_usage_or_outcome(self):
        exporter = runpy.run_path(str(ROOT / "scripts" / "export-runs.py"))
        result, _ = fixture()
        result.update(agent_result=None, verifier_result=None, reward_valid=False,
                      exception_info={"exception_type": "SetupError", "exception_message": "setup failed"})
        def read(directory, name):
            if name != "result.json": raise FileNotFoundError(name)
            data = json.dumps(result).encode()
            return data, {"path": str(directory / name), "sha256": exporter["sha"](data)}
        with patch.dict(exporter["snapshot_trial"].__globals__, read_evidence=read):
            files, trace, info, journal_hash = exporter["snapshot_trial"](Path("synthetic-trial"), "synthetic-task", "A")
        self.assertEqual(trace, [])
        self.assertIsNone(info["passed"])
        self.assertIsNone(info["total_tokens"])
        self.assertIsNone(journal_hash)
        self.assertIsNone(info["usage_records"])
        self.assertIsNone(info["unknown_usage_records"])
        self.assertEqual(info["execution_status"], "failed")
        self.assertNotIn("agent/trp2-receipts.jsonl", files)

    def test_snapshot_summary_cli_preserves_all_fifteen_outcomes_but_exits_incomplete(self):
        _, files = self.build_manifest()
        result_path = next(p for p in files if p.endswith("result.json"))
        result = json.loads(files[result_path])
        result["verifier_result"]["rewards"]["reward"] = 0
        result["agent_result"]["metadata"]["exit_code"] = 1
        result["exception_info"] = {"exception_type": "RuntimeError", "exception_message": "Routed Pi exited with status 1"}
        files[result_path] = json.dumps(result)
        readers = self.mocked_reads(files)
        with readers[0], readers[1], patch("sys.stdout", new_callable=io.StringIO) as stdout, patch.object(Path, "write_text") as write:
            status = MAIN([str(ROOT / "manifest.json"), "--allow-incomplete-evidence", "--validate-only"])
            report = json.loads(stdout.getvalue())
            self.assertEqual(status, 1)
            self.assertFalse(report["complete"])
            self.assertEqual(report["evidence_mode"], "incomplete-evidence-snapshot")
            self.assertEqual(report["loaded_pairs"], 15)
            self.assertEqual(sum(t["passed"] is False for t in report["trials"]), 1)
            write.assert_not_called()

    def build_manifest(self):
        ids = MODULE["official_ids"]()
        manifest = {task: {config: f"trials/{index}-{config}" for config in MODULE["CONFIGS"]} for index, task in enumerate(ids)}
        files = {"manifest.json": json.dumps(manifest)}
        for task, entries in manifest.items():
            for config, directory in entries.items():
                result, records = fixture(task, directory, config)
                for name, text in evidence_text(result, records).items():
                    files[str((ROOT / directory / ("agent" if name.endswith("jsonl") else "") / name).resolve())] = text
        return manifest, files

    def mocked_reads(self, files):
        real_read = Path.read_text

        def read(path, **kwargs):
            if path.name == "HELDOUT.md":
                return real_read(path, **kwargs)
            return files["manifest.json" if path.name == "manifest.json" else str(path.resolve())]

        return patch.object(Path, "read_text", read), patch.object(Path, "read_bytes", lambda path: read(path).encode())

    def test_full_manifest_and_reused_evidence(self):
        manifest, files = self.build_manifest()
        readers = self.mocked_reads(files)
        with readers[0], readers[1]:
            report = SUMMARIZE(ROOT / "manifest.json")
            self.assertTrue(report["complete"], report["errors"])
            self.assertEqual(report["configurations"]["Best"]["total"], 5)
            self.assertEqual(report["configurations"]["A"]["passes"], 5)
            task = next(iter(manifest))
            manifest[task]["B"] = manifest[task]["A"]
            files["manifest.json"] = json.dumps(manifest)
            report = SUMMARIZE(ROOT / "manifest.json")
            self.assertFalse(report["complete"])
            self.assertTrue(any("duplicate counted pair" in e for e in report["errors"]))

    def test_missing_extra_ids_configs_and_duplicate_json(self):
        manifest, files = self.build_manifest()
        readers = self.mocked_reads(files)
        with readers[0], readers[1]:
            for bad in ({}, {**manifest, "extra": {}}, {**manifest, next(iter(manifest)): {"A": "x"}}):
                files["manifest.json"] = json.dumps(bad)
                try:
                    report = SUMMARIZE(ROOT / "manifest.json")
                    self.assertFalse(report["complete"])
                except ValueError:
                    pass
            files["manifest.json"] = '{"duplicate": 1, "duplicate": 2}'
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                SUMMARIZE(ROOT / "manifest.json")

    def test_validate_only_and_markdown_gate(self):
        _, files = self.build_manifest()
        readers = self.mocked_reads(files)
        with readers[0], readers[1], patch.object(Path, "write_text") as write, patch("sys.stdout", new_callable=io.StringIO) as stdout:
            self.assertEqual(MAIN([str(ROOT / "manifest.json"), "--validate-only"]), 0)
            self.assertTrue(json.loads(stdout.getvalue())["complete"])
            write.assert_not_called()
            self.assertEqual(MAIN([str(ROOT / "manifest.json"), "--markdown", "synthetic.md"]), 0)
            write.assert_called_once()
            write.reset_mock()
            files["manifest.json"] = "{}"
            self.assertEqual(MAIN([str(ROOT / "manifest.json"), "--markdown", "synthetic.md"]), 1)
            write.assert_not_called()


if __name__ == "__main__":
    unittest.main()

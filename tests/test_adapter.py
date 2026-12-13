"""Offline adapter tests: async fake environment, no providers or benchmark tasks."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("adapter_under_test", ROOT / "trp2_harbor.py")
ADAPTER = importlib.util.module_from_spec(spec)
try:
    import harbor.agents.installed.base
except ModuleNotFoundError:
    # Keep this suite runnable with plain Python and no dependency installation.
    class InstalledStub:
        @property
        def extra_env(self):
            return dict(self._extra_env)

    names = ("harbor", "harbor.agents", "harbor.agents.installed", "harbor.agents.installed.base",
             "harbor.environments", "harbor.environments.base", "harbor.models", "harbor.models.agent", "harbor.models.agent.context")
    stubs = {name: ModuleType(name) for name in names}
    stubs["harbor.agents.installed.base"].BaseInstalledAgent = InstalledStub
    stubs["harbor.environments.base"].BaseEnvironment = object
    stubs["harbor.models.agent.context"].AgentContext = SimpleNamespace
    with patch.dict(sys.modules, stubs):
        spec.loader.exec_module(ADAPTER)
    Context = SimpleNamespace
else:
    spec.loader.exec_module(ADAPTER)
    from harbor.models.agent.context import AgentContext as Context


class FakeEnvironment:
    def __init__(self, journal, error=None, download_error=None, return_code=0):
        self.journal = journal
        self.error = error
        self.download_error = download_error
        self.result = SimpleNamespace(return_code=return_code, stdout="synthetic stdout", stderr="synthetic stderr")
        self.downloads = []
        self.executions = []

    async def exec(self, **kwargs):
        self.executions.append(kwargs)
        if self.error is not None:
            raise self.error
        return self.result

    async def download_file(self, source, destination):
        self.downloads.append((source, destination))
        if self.download_error is not None:
            raise self.download_error
        destination.write_text(self.journal, encoding="utf-8")


def records(configuration="Best"):
    identity = "synthetic-adapter-session"
    return [
        {"type": "task_start", "id": identity, "configuration": configuration},
        {"type": "decision", "id": identity, "sequence": 1},
        {"type": "usage", "id": identity, "sequence": 1, "measured": True, "modelMatches": True,
         "stopReason": "stop", "input": 10, "cacheRead": 20, "cacheWrite": 30, "output": 4, "totalTokens": 64,
         "usd": 0.25, "costFromProvider": True, "costSource": "provider"},
        {"type": "task_receipt", "id": identity, "completed": 1, "unknownUsage": 0, "failure": None},
    ]


def journal(rows):
    return "\n".join(json.dumps(row) for row in rows) + "\n"


class AdapterTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="trp2-adapter-test-")
        self.addCleanup(self.temp.cleanup)
        self.logs = Path(self.temp.name) / "logs"
        self.agent = object.__new__(ADAPTER.RoutedAgent)
        self.agent.logs_dir = self.logs
        self.agent._extra_env = {"TRP2_CONFIGURATION": "Best"}
        self.agent.plugin_sha256 = "synthetic-plugin-sha"
        self.context = Context(n_input_tokens=None, n_cache_tokens=None, n_output_tokens=None, cost_usd=None, metadata=None)

    async def run_agent(self, environment):
        await self.agent.run("Synthetic non-benchmark instruction", environment, self.context)

    def assert_unknown_totals(self):
        self.assertIsNone(self.context.n_input_tokens)
        self.assertIsNone(self.context.n_cache_tokens)
        self.assertIsNone(self.context.n_output_tokens)
        self.assertIsNone(self.context.cost_usd)

    async def test_success_preserves_totals_metadata_and_stdout(self):
        env = FakeEnvironment(journal(records()))
        await self.run_agent(env)
        self.assertEqual(self.agent.version(), "0.1.3")
        self.assertEqual(self.context.n_input_tokens, 60)
        self.assertEqual(self.context.n_cache_tokens, 20)
        self.assertEqual(self.context.n_output_tokens, 4)
        self.assertEqual(self.context.cost_usd, 0.25)
        metadata = self.context.metadata
        self.assertTrue(metadata["journal_complete"])
        self.assertTrue(metadata["usage_complete"])
        self.assertTrue(metadata["journal_downloaded"])
        self.assertEqual(metadata["usage_records"], 1)
        self.assertEqual(metadata["exit_code"], 0)
        self.assertEqual(metadata["configuration"], "Best")
        self.assertEqual(metadata["plugin_sha256"], "synthetic-plugin-sha")
        self.assertEqual(metadata["pi_version"], "1.10.0")
        self.assertTrue(metadata["plugin_loaded"])
        self.assertFalse(metadata["observer_loaded"])
        self.assertEqual((self.logs / "pi-stdout.txt").read_text(), "synthetic stdout")
        self.assertEqual(len(env.downloads), 1)
        self.assertEqual(env.executions[0]["timeout_sec"], 1800)

    async def test_timeout_preserves_prefix_sanitized_output_and_original_exception(self):
        secret = "synthetic-secret-do-not-log"
        error = TimeoutError("execution timeout " + secret)
        error.stdout = ("partial stdout " + secret).encode()
        env = FakeEnvironment(journal(records()[:-1]), error=error)
        with patch.dict(os.environ, {"NVIDIA_API_KEY": secret}):
            with self.assertRaises(TimeoutError) as caught:
                await self.run_agent(env)
        self.assertIs(caught.exception, error)
        self.assertEqual(len(env.downloads), 1)
        self.assertFalse(self.context.metadata["journal_complete"])
        self.assertEqual(self.context.metadata["usage_records"], 1)
        self.assertIsNone(self.context.metadata["exit_code"])
        self.assertTrue(self.context.metadata["plugin_loaded"])
        self.assert_unknown_totals()
        self.assertEqual((self.logs / "trp2-receipts.jsonl").read_text(), env.journal)
        for name in ("pi-stdout.txt", "pi-stderr.txt", "pi-failure.json"):
            text = (self.logs / name).read_text()
            self.assertNotIn(secret, text)
            self.assertIn("[REDACTED]", text)
        self.assertNotIn(secret, json.dumps(self.context.metadata))

    async def test_download_missing_does_not_mask_original_timeout(self):
        original = TimeoutError("synthetic exec timeout")
        env = FakeEnvironment("", error=original, download_error=FileNotFoundError("synthetic missing journal"))
        with self.assertRaises(TimeoutError) as caught:
            await self.run_agent(env)
        self.assertIs(caught.exception, original)
        self.assertEqual(len(env.downloads), 1)
        self.assertFalse(self.context.metadata["journal_downloaded"])
        self.assertFalse(self.context.metadata["journal_complete"])
        self.assertFalse(self.context.metadata["plugin_loaded"])
        self.assertIsNone(self.context.metadata["exit_code"])
        self.assertEqual(self.context.metadata["evidence_errors"][0]["type"], "FileNotFoundError")
        self.assert_unknown_totals()

    async def test_truncated_final_line_keeps_readable_prefix_on_timeout(self):
        original = TimeoutError("synthetic timeout")
        env = FakeEnvironment(journal(records()[:-1]) + '{"type":"task_receipt"', error=original)
        with self.assertRaises(TimeoutError) as caught:
            await self.run_agent(env)
        self.assertIs(caught.exception, original)
        self.assertEqual(self.context.metadata["usage_records"], 1)
        self.assertFalse(self.context.metadata["journal_complete"])
        self.assert_unknown_totals()

    async def test_unknown_zero_usage_does_not_become_known_totals(self):
        rows = records()
        rows[2].update(measured=False, stopReason="error", costSource="unknown", costFromProvider=None, usd=0,
                       input=0, cacheRead=0, cacheWrite=0, output=0, totalTokens=0)
        rows[-1]["unknownUsage"] = 1
        env = FakeEnvironment(journal(rows), return_code=1)
        with self.assertRaisesRegex(RuntimeError, "Routed Pi exited with status 1"):
            await self.run_agent(env)
        self.assertTrue(self.context.metadata["journal_complete"])
        self.assertFalse(self.context.metadata["usage_complete"])
        self.assertEqual(self.context.metadata["exit_code"], 1)
        self.assert_unknown_totals()

    async def test_missing_tokens_or_unknown_receipt_poison_whole_totals(self):
        for change in ("tokens", "unknown_count", "incomplete_count"):
            with self.subTest(change=change):
                rows = records()
                if change == "tokens": rows[2]["input"] = None
                elif change == "unknown_count": rows[-1]["unknownUsage"] = 1
                else: rows[-1]["completed"] = 2
                await self.run_agent(FakeEnvironment(journal(rows)))
                self.assertFalse(self.context.metadata["usage_complete"])
                self.assert_unknown_totals()

    async def test_success_missing_download_still_reports_capture_failure(self):
        env = FakeEnvironment("", download_error=FileNotFoundError("synthetic journal missing"))
        with self.assertRaises(FileNotFoundError):
            await self.run_agent(env)
        self.assertEqual(self.context.metadata["exit_code"], 0)
        self.assertFalse(self.context.metadata["journal_complete"])
        self.assert_unknown_totals()

    async def test_nonzero_exit_is_not_masked_by_missing_download(self):
        env = FakeEnvironment("", return_code=1, download_error=FileNotFoundError("synthetic missing journal"))
        with self.assertRaisesRegex(RuntimeError, "Routed Pi exited with status 1"):
            await self.run_agent(env)
        self.assertEqual(len(env.downloads), 1)
        self.assertEqual(self.context.metadata["exit_code"], 1)
        self.assertEqual(self.context.metadata["execution_error"]["type"], "RuntimeError")
        self.assert_unknown_totals()

    async def test_baseline_nonzero_exit_keeps_complete_measured_evidence(self):
        self.agent._extra_env = {"TRP2_CONFIGURATION": "B"}
        env = FakeEnvironment(journal(records("B")), return_code=1)
        with self.assertRaisesRegex(RuntimeError, "status 1"):
            await self.run_agent(env)
        self.assertEqual(self.context.metadata["configuration"], "B")
        self.assertTrue(self.context.metadata["observer_loaded"])
        self.assertFalse(self.context.metadata["plugin_loaded"])
        self.assertTrue(self.context.metadata["journal_complete"])
        self.assertEqual(self.context.n_input_tokens, 60)

    async def test_log_write_failure_does_not_prevent_journal_capture_or_mask_timeout(self):
        original = TimeoutError("synthetic timeout")
        env = FakeEnvironment(journal(records()), error=original)
        real_write = Path.write_text
        def write(path, *args, **kwargs):
            if path.name == "pi-stdout.txt":
                raise OSError("synthetic stdout write failure")
            return real_write(path, *args, **kwargs)
        with patch.object(Path, "write_text", write):
            with self.assertRaises(TimeoutError) as caught:
                await self.run_agent(env)
        self.assertIs(caught.exception, original)
        self.assertEqual(len(env.downloads), 1)
        self.assertTrue(self.context.metadata["journal_complete"])
        self.assertIsNone(self.context.metadata["exit_code"])
        self.assertEqual(self.context.n_input_tokens, 60)
        self.assertEqual(self.context.metadata["evidence_errors"][0]["type"], "OSError")

    async def test_cancellation_also_preserves_journal_and_exception(self):
        original = asyncio.CancelledError("synthetic cancellation")
        env = FakeEnvironment(journal(records()[:-1]), error=original)
        with self.assertRaises(asyncio.CancelledError) as caught:
            await self.run_agent(env)
        self.assertIs(caught.exception, original)
        self.assertEqual(len(env.downloads), 1)
        self.assertEqual(self.context.metadata["usage_records"], 1)
        self.assertIsNone(self.context.metadata["exit_code"])
        self.assert_unknown_totals()


if __name__ == "__main__":
    unittest.main()

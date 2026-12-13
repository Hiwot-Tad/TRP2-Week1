"""Installed Pi router adapter for Harbor 0.28.0."""
import json
import hashlib
import os
import math
import re
from pathlib import Path
from shlex import quote
from harbor.agents.installed.base import BaseInstalledAgent
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext

class RoutedAgent(BaseInstalledAgent):
    @staticmethod
    def name() -> str:
        return "trp2-routed"

    def version(self) -> str:
        return "0.1.3"

    async def install(self, environment: BaseEnvironment) -> None:
        result = await environment.exec(command="test -f /opt/pi/node_modules/@earendil-works/pi-coding-agent/package.json && pi --version")
        if result.return_code == 0 and (result.stdout or "").strip() == "1.10.0":
            return
        runtime = Path(__file__).resolve().parent / "jobs" / "runtime"
        archive = runtime / "pi-runtime.tar.gz"
        manifest_file = runtime / "runtime-manifest.json"
        if archive.is_file() and manifest_file.is_file():
            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
            expected = manifest["sha256"]
            if manifest["pi_version"] != "1.10.0" or manifest["node_version"] != "v24.24.0":
                raise RuntimeError("Runtime manifest platform mismatch")
            if hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
                raise RuntimeError("Runtime archive checksum mismatch")
            await environment.upload_file(archive, "/tmp/trp2-pi-runtime.tar.gz")
            installed = await self.exec_as_root(environment,
                command="echo " + quote(expected + "  /tmp/trp2-pi-runtime.tar.gz") +
                        " | sha256sum -c - && tar -xzf /tmp/trp2-pi-runtime.tar.gz -C / && chmod -R a+rX /opt/pi",
                timeout_sec=180)
            if installed.return_code:
                raise RuntimeError("Pinned offline runtime installation failed")
            verified = await self.exec_as_agent(environment, command="/usr/local/bin/pi --version && /usr/local/bin/node --version")
            if (verified.stdout or "").strip().splitlines() != ["1.10.0", "v24.24.0"]:
                raise RuntimeError("Pinned offline runtime did not verify")
            return
        await self.ensure_system_dependencies(environment, ("curl",))
        installer = Path(__file__).resolve().parent / "scripts" / "install-pi.sh"
        await environment.upload_file(installer, "/tmp/trp2-install-pi.sh")
        await self.exec_as_root(environment, command="bash /tmp/trp2-install-pi.sh", timeout_sec=600)
        result = await self.exec_as_agent(environment, command="pi --version")
        if (result.stdout or "").strip() != "1.10.0":
            raise RuntimeError("Pinned Pi installation did not verify")

    async def configure(self, environment: BaseEnvironment) -> None:
        root = Path(__file__).resolve().parent / "routed"
        result = await self.exec_as_root(environment, command="mkdir -p /opt/trp2/routed")
        if result.return_code:
            raise RuntimeError("Cannot prepare extension directory")
        digest = hashlib.sha256()
        for source in sorted(root.iterdir()):
            if source.suffix in {".mjs", ".ts", ".json"}:
                digest.update(source.name.encode() + b"\0" + source.read_bytes())
                await environment.upload_file(source, "/opt/trp2/routed/" + source.name)
        self.plugin_sha256 = digest.hexdigest()
        result = await self.exec_as_root(environment, command="chmod -R a+rX /opt/trp2/routed")
        if result.return_code:
            raise RuntimeError("Cannot set extension permissions")

    def _sanitize(self, content) -> str:
        if isinstance(content, bytes):
            content = content.decode("utf-8", errors="replace")
        text = str(content or "")
        for source in (os.environ, self.extra_env):
            for key, secret in source.items():
                if secret and re.search(r"API_KEY|TOKEN|SECRET|PASSWORD", key, re.I):
                    text = text.replace(secret, "[REDACTED]")
        return re.sub(r"(?i)\bBearer\s+[^\s\"',;}]+", "Bearer [REDACTED]", text)

    async def _capture_run_evidence(self, environment, context, trace, result, execution_error):
        configuration = self.extra_env.get("TRP2_CONFIGURATION", "Best")
        logs = Path(self.logs_dir)
        destination = logs / "trp2-receipts.jsonl"
        records, errors = [], []
        journal_error = False
        metadata = {"pi_version": "1.10.0", "receipt_file": destination.name,
                    "plugin_sha256": getattr(self, "plugin_sha256", None),
                    "configuration": configuration, "exit_code": result.return_code if result is not None else None,
                    "journal_complete": False, "journal_downloaded": False, "usage_complete": False, "usage_records": 0,
                    "plugin_loaded": False, "observer_loaded": False}
        context.metadata = metadata
        context.n_input_tokens = context.n_cache_tokens = context.n_output_tokens = None
        context.cost_usd = None
        if execution_error is not None:
            metadata["execution_error"] = {"type": type(execution_error).__name__,
                                           "message": self._sanitize(str(execution_error))}
        try:
            logs.mkdir(parents=True, exist_ok=True)
            output = result if result is not None else execution_error
            stdout = getattr(output, "stdout", None) or getattr(output, "output", None) or ""
            stderr = getattr(output, "stderr", None) or ""
            if execution_error is not None and not stderr:
                stderr = type(execution_error).__name__ + ": " + str(execution_error)
            for filename, content in (("pi-stdout.txt", stdout), ("pi-stderr.txt", stderr)):
                (logs / filename).write_text(self._sanitize(content), encoding="utf-8")
            if execution_error is not None:
                (logs / "pi-failure.json").write_text(json.dumps(metadata["execution_error"]), encoding="utf-8")
        except Exception as error:
            errors.append(error)
        try:
            # Attempt this even if exec or local stdout capture failed.
            await environment.download_file(trace, destination)
            metadata["journal_downloaded"] = True
            for line in destination.read_text(encoding="utf-8-sig").splitlines():
                if line.strip():
                    record = json.loads(line)
                    if not isinstance(record, dict):
                        raise ValueError("Receipt journal record is not an object")
                    records.append(record)
        except Exception as error:
            journal_error = True
            errors.append(error)
        usage = [r for r in records if r.get("type") == "usage"]
        starts = [r for r in records if r.get("type") == "task_start"]
        endings = [r for r in records if r.get("type") == "task_receipt"]
        complete = (metadata["journal_downloaded"] and not journal_error and len(starts) == len(endings) == 1
                    and records[0] is starts[0] and records[-1] is endings[0]
                    and isinstance(starts[0].get("id"), str) and bool(starts[0]["id"])
                    and all(r.get("id") == starts[0]["id"] for r in records)
                    and type(endings[0].get("completed")) is int and endings[0]["completed"] == len(usage)
                    and not any(r.get("type") == "usage_missing" for r in records))
        metadata.update(journal_complete=bool(complete), usage_records=len(usage),
                        plugin_loaded=configuration == "Best" and bool(starts),
                        observer_loaded=configuration in {"A", "B"} and bool(starts))
        fields = ("input", "cacheRead", "cacheWrite", "output", "totalTokens")
        known = (complete and type(endings[0].get("unknownUsage")) is int and endings[0]["unknownUsage"] == 0
                 and all(r.get("measured") is True and r.get("modelMatches") is True
                         and r.get("stopReason") in ("stop", "length", "toolUse")
                         and all(type(r.get(k)) is int and r[k] >= 0 for k in fields)
                         and sum(r[k] for k in fields[:4]) == r["totalTokens"] for r in usage))
        metadata["usage_complete"] = bool(known)
        if known:
            context.n_input_tokens = sum(r["input"] + r["cacheRead"] + r["cacheWrite"] for r in usage)
            context.n_cache_tokens = sum(r["cacheRead"] for r in usage)
            context.n_output_tokens = sum(r["output"] for r in usage)
            if usage and all(r.get("costFromProvider") is True and r.get("costSource") == "provider"
                             and type(r.get("usd")) in (int, float) and math.isfinite(r["usd"]) and r["usd"] >= 0 for r in usage):
                context.cost_usd = sum(r["usd"] for r in usage)
        if errors:
            metadata["evidence_errors"] = [{"type": type(error).__name__, "message": self._sanitize(str(error))} for error in errors]
            if execution_error is None:
                raise errors[0]

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        trace = "/tmp/trp2-harbor-receipts.jsonl"
        result = None
        execution_error = None
        try:
            result = await environment.exec(
                command="PATH=/usr/local/bin:$PATH /usr/local/bin/node /opt/trp2/routed/launch.mjs prompt " + quote(instruction),
                env={"TRP2_TRACE": trace}, timeout_sec=1800,
            )
            if result.return_code:
                raise RuntimeError(f"Routed Pi exited with status {result.return_code}")
        except BaseException as error:
            execution_error = error
            raise
        finally:
            try:
                await self._capture_run_evidence(environment, context, trace, result, execution_error)
            except BaseException:
                if execution_error is None:
                    raise

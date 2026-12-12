"""Installed Pi router adapter for Harbor 0.28.0."""
import json
import hashlib
import os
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
        return "0.1.0"

    async def install(self, environment: BaseEnvironment) -> None:
        result = await environment.exec(command="test -f /opt/pi/node_modules/@earendil-works/pi-coding-agent/package.json && pi --version")
        if result.return_code == 0 and (result.stdout or "").strip() == "1.10.0":
            return
        await self.ensure_system_dependencies(environment, ("curl", "ca-certificates", "tar"))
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

    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        trace = "/tmp/trp2-harbor-receipts.jsonl"
        configuration = self.extra_env.get("TRP2_CONFIGURATION", "Best")
        result = await environment.exec(
            command="node /opt/trp2/routed/launch.mjs prompt " + quote(instruction),
            env={"TRP2_TRACE": trace}, timeout_sec=1800,
        )
        logs = Path(self.logs_dir)
        logs.mkdir(parents=True, exist_ok=True)
        for filename, content in [("pi-stdout.txt", result.stdout or ""), ("pi-stderr.txt", result.stderr or "")]:
            for key in ("OPENROUTER_API_KEY", "GEMINI_API_KEY", "NVIDIA_API_KEY"):
                secret = os.environ.get(key)
                if secret:
                    content = content.replace(secret, "[REDACTED]")
            (logs / filename).write_text(content, encoding="utf-8")
        destination = logs / "trp2-receipts.jsonl"
        destination.parent.mkdir(parents=True, exist_ok=True)
        await environment.download_file(trace, destination)
        records = [json.loads(line) for line in destination.read_text().splitlines() if line]
        usage = [r for r in records if r["type"] == "usage"]
        context.n_input_tokens = sum((r.get("input") or 0) + (r.get("cacheRead") or 0) + (r.get("cacheWrite") or 0) for r in usage)
        context.n_cache_tokens = sum(r.get("cacheRead") or 0 for r in usage)
        context.n_output_tokens = sum(r.get("output") or 0 for r in usage)
        if usage and all(r.get("costFromProvider") is True for r in usage):
            context.cost_usd = sum(r["usd"] for r in usage)
        context.metadata = {"pi_version": "1.10.0", "receipt_file": destination.name, "plugin_sha256": self.plugin_sha256,
                            "usage_records": len(usage), "exit_code": result.return_code,
                            "configuration": configuration,
                            "plugin_loaded": configuration == "Best" and any(r["type"] == "task_start" for r in records),
                            "observer_loaded": configuration in {"A", "B"} and any(r["type"] == "task_start" for r in records)}
        if result.return_code:
            raise RuntimeError(f"Routed Pi exited with status {result.return_code}")


"""Term 11 - Sandbox.

Where the agent's commands run, and what they can reach.

``LocalSandbox`` is a guardrail, not isolation: it pins paths inside one
folder, runs only allow-listed programs without a shell, scrubs the
environment (no API keys leak into a command) and enforces a timeout. It
cannot stop an allowed program such as ``python`` from opening a socket or
reading other files. For that you need an OS boundary: ``DockerSandbox``
below (no network, one mounted folder), macOS ``sandbox-exec``, bubblewrap,
or NVIDIA OpenShell as OpenWorker uses (see ``harness/runtime/src/sandbox.rs``).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


class SandboxError(Exception):
    pass


@dataclass
class CommandResult:
    argv: list[str]
    exit_code: int
    output: str
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out


SAFE_ENV_KEYS = ("PATH", "LANG", "LC_ALL", "SYSTEMROOT", "TMPDIR", "TEMP", "TMP")


class LocalSandbox:
    def __init__(
        self,
        root: str | Path,
        *,
        allowed_programs: tuple[str, ...] = ("python", "ls", "cat", "echo"),
        timeout_s: float = 60.0,
        max_output_chars: int = 20_000,
    ) -> None:
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise SandboxError(f"Sandbox root does not exist: {self.root}")
        self.allowed_programs = allowed_programs
        self.timeout_s = timeout_s
        self.max_output_chars = max_output_chars

    # -- files -------------------------------------------------------------
    def resolve(self, relative: str) -> Path:
        """Map a model-supplied path into the root, refusing escapes (.., absolute, symlinks)."""
        candidate = Path(relative)
        if candidate.is_absolute():
            raise SandboxError(f"Absolute paths are not allowed: {relative}")
        resolved = (self.root / candidate).resolve()
        if resolved != self.root and self.root not in resolved.parents:
            raise SandboxError(f"Path escapes the sandbox: {relative}")
        return resolved

    def read(self, relative: str) -> str:
        path = self.resolve(relative)
        if not path.is_file():
            raise SandboxError(f"No such file: {relative}")
        return path.read_text(encoding="utf-8")

    def write(self, relative: str, content: str) -> None:
        path = self.resolve(relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def list(self, relative: str = ".") -> list[str]:
        base = self.resolve(relative)
        return sorted(
            str(p.relative_to(self.root))
            for p in base.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts
        )

    # -- commands ----------------------------------------------------------
    def _env(self) -> dict[str, str]:
        env = {k: os.environ[k] for k in SAFE_ENV_KEYS if k in os.environ}
        env.update({"HOME": str(self.root), "PYTHONDONTWRITEBYTECODE": "1"})
        return env

    def _program(self, name: str) -> str:
        if name not in self.allowed_programs:
            raise SandboxError(
                f"Program '{name}' is not allowed. Allowed: {', '.join(self.allowed_programs)}"
            )
        if name == "python":
            return sys.executable  # the same interpreter (and venv) as the harness
        found = shutil.which(name)
        if not found:
            raise SandboxError(f"Program '{name}' is not installed")
        return found

    def run(self, argv: list[str]) -> CommandResult:
        if not argv:
            raise SandboxError("Empty command")
        cmd = [self._program(argv[0]), *argv[1:]]
        try:
            proc = subprocess.run(
                cmd,
                cwd=self.root,
                env=self._env(),
                capture_output=True,
                text=True,
                timeout=self.timeout_s,
                shell=False,
            )
        except subprocess.TimeoutExpired as exc:
            out = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
            return CommandResult(argv, -1, out[-self.max_output_chars :], timed_out=True)
        output = (proc.stdout + proc.stderr)[-self.max_output_chars :]
        return CommandResult(argv, proc.returncode, output)


class DockerSandbox(LocalSandbox):
    """Same file API; commands run in a throwaway container with no network.

    Requires Docker. Only the sandbox root is mounted, read-write, at /work.
    """

    def __init__(self, root: str | Path, *, image: str = "python:3.13-slim", **kwargs) -> None:
        super().__init__(root, **kwargs)
        self.image = image

    def docker_argv(self, argv: list[str]) -> list[str]:
        if argv[0] not in self.allowed_programs:
            raise SandboxError(f"Program '{argv[0]}' is not allowed")
        return [
            "docker", "run", "--rm",
            "--network", "none",
            "--memory", "512m", "--cpus", "1", "--pids-limit", "128",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "-v", f"{self.root}:/work", "-w", "/work",
            self.image, *argv,
        ]  # fmt: skip

    def run(self, argv: list[str]) -> CommandResult:
        if not shutil.which("docker"):
            raise SandboxError("Docker is not installed")
        cmd = self.docker_argv(argv)
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout_s)
        except subprocess.TimeoutExpired:
            return CommandResult(argv, -1, "", timed_out=True)
        return CommandResult(argv, proc.returncode, (proc.stdout + proc.stderr)[-self.max_output_chars :])

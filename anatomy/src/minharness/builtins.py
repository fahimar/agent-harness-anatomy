"""The workspace tools every demo agent gets, all routed through the sandbox."""

from __future__ import annotations

from .sandbox import LocalSandbox
from .tools import Tool, schema


def workspace_tools(sandbox: LocalSandbox) -> list[Tool]:
    def run_command(args: dict) -> str:
        result = sandbox.run(args["argv"])
        status = "timed out" if result.timed_out else f"exit code {result.exit_code}"
        return f"$ {' '.join(args['argv'])}\n({status})\n{result.output}"

    return [
        Tool(
            "read_file",
            "Read a UTF-8 text file from the workspace. Paths are relative to the workspace root.",
            schema({"path": {"type": "string"}}),
            lambda a: sandbox.read(a["path"]),
            read_only=True,
        ),
        Tool(
            "list_files",
            "List every file under a workspace folder, recursively, as relative paths.",
            schema({"path": {"type": "string", "default": "."}}, required=[]),
            lambda a: "\n".join(sandbox.list(a.get("path", "."))),
            read_only=True,
        ),
        Tool(
            "write_file",
            "Create or overwrite a UTF-8 text file in the workspace with the full new content.",
            schema({"path": {"type": "string"}, "content": {"type": "string"}}),
            lambda a: (sandbox.write(a["path"], a["content"]), f"wrote {a['path']}")[1],
        ),
        Tool(
            "run_command",
            "Run one allow-listed program in the workspace without a shell, e.g. "
            '["python", "-m", "pytest", "-q"]. Returns exit code and output.',
            schema({"argv": {"type": "array", "items": {"type": "string"}, "minItems": 1}}),
            run_command,
        ),
    ]

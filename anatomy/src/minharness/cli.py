"""Command line: ``minharness demo`` and ``minharness trace``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import demo
from .harness import build_agent
from .trace import read_trace, summarize

# Which of the 12 terms each trace event shows.
TERM_OF = {
    "run_start": "1 agent loop",
    "model_call": "1 agent loop",
    "tool_call": "2 tool definition",
    "permission": "10 permission mode",
    "tool_result": "3 context (curated)",
    "compaction": "4 compaction",
    "verification": "9 verification loop",
    "run_end": "12 trace",
}


def _line(e: dict) -> str:
    who = "  sub " if e.get("parent_run_id") else "      "
    kind = e["kind"]
    if kind == "model_call":
        detail = f"stop={e['stop_reason']} tools={e['tool_calls']} {e['text'][:70]!r}"
    elif kind == "tool_call":
        detail = f"{e['tool']} {json.dumps(e['input'])[:80]}"
        if e["tool"] == "load_skill":
            detail += "   <- 6 skills"
        elif e["tool"] == "delegate":
            detail += "   <- 7 subagent"
        elif e["tool"].startswith("memory_"):
            detail += "   <- 8 agent memory"
        elif e["tool"] == "run_command":
            detail += "   <- 11 sandbox"
    elif kind == "permission":
        detail = f"{e['tool']}: {e['mode']} -> {'allowed' if e['allowed'] else 'DENIED'} ({e['reason'][:60]})"
    elif kind == "tool_result":
        detail = f"{e['tool']} {'ERROR ' if e['is_error'] else ''}{e['output'][:60]!r}"
    elif kind == "compaction":
        detail = f"{e['before_tokens']} -> {e['after_tokens']} tokens, {e['dropped_messages']} messages summarized"
    elif kind == "verification":
        detail = f"attempt {e['attempt']}: {'PASSED' if e['passed'] else 'FAILED'}"
    elif kind == "run_end":
        detail = f"reason={e['reason']} model_calls={e['model_calls']}"
    else:
        detail = ""
    return f"{who}{kind:<13} [{TERM_OF.get(kind, ''):<20}] {detail}"


def cmd_demo(args: argparse.Namespace) -> int:
    workspace = demo.fresh_workspace(Path(args.workspace) if args.workspace else None)
    trace_path = Path(args.trace) if args.trace else workspace / ".agent" / "trace.jsonl"

    if args.live:
        from .models.anthropic_model import AnthropicModel

        def ask(tool: str, tool_input: dict) -> bool:
            answer = input(f"\nApprove {tool} {json.dumps(tool_input)[:200]}? [y/N] ")
            return answer.strip().lower() in ("y", "yes")

        model = AnthropicModel(effort=args.effort)
        parts = build_agent(
            workspace,
            model,
            child_model_factory=lambda: AnthropicModel(effort="low"),
            approver=ask,
            trace_path=trace_path,
        )
    else:

        def auto_approve(tool: str, tool_input: dict) -> bool:
            print(f"      (demo approver: {tool} {tool_input.get('path', '')} approved)")
            return True

        parts = build_agent(
            workspace,
            demo.main_script(),
            child_model_factory=demo.child_script,
            approver=auto_approve,
            trace_path=trace_path,
            compactor=demo.demo_compactor(),
        )

    for warning in parts.warnings:
        print(f"warning: {warning}")
    print(f"workspace: {workspace}\n5 instruction file: {'loaded' if 'AGENTS.md' in parts.agent.system else 'none'}"
          f" | 6 skills: {', '.join(parts.skills.skills) or 'none'} | 11 sandbox: {parts.sandbox.root}\n")
    result = parts.agent.run(demo.TASK)

    print("\n".join(_line(e) for e in parts.tracer.events))
    print(f"\nresult: {result.stop_reason} after {result.model_calls} model calls")
    print(f"answer: {result.final_text}")
    print(f"memory ({parts.memory.path.name}):\n{parts.memory.snapshot() or '(empty)'}")
    print(f"trace: {trace_path}  (run `minharness trace {trace_path}`)")
    return 0 if result.verified else 1


def cmd_trace(args: argparse.Namespace) -> int:
    events = read_trace(args.path)
    print(json.dumps(summarize(events), indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="minharness", description="A minimal agent harness, one module per term.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("demo", help="Run the bug-fix demo (offline by default)")
    p.add_argument("--live", action="store_true", help="Use Claude through the Anthropic API instead of the script")
    p.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    p.add_argument("--workspace", help="Folder to copy the demo project into (default: a temp folder)")
    p.add_argument("--trace", help="Where to write the JSONL trace")
    p.set_defaults(func=cmd_demo)

    t = sub.add_parser("trace", help="Summarize a JSONL trace")
    t.add_argument("path")
    t.set_defaults(func=cmd_trace)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

"""Term 12 - Trace.

One JSON line per step: every model call, tool call, permission decision,
compaction and verification. Append-only, so a crashed run still leaves a
readable record. ``summarize`` turns a trace into the numbers you check first
when a run goes wrong, and traces are the raw material for evals.
"""

from __future__ import annotations

import json
import time
import uuid
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


@dataclass
class Tracer:
    path: Optional[Path] = None
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    parent_run_id: Optional[str] = None
    events: list[dict[str, Any]] = field(default_factory=list)
    _seq: int = 0

    def __post_init__(self) -> None:
        if self.path is not None:
            self.path = Path(self.path)
            self.path.parent.mkdir(parents=True, exist_ok=True)

    def event(self, kind: str, **data: Any) -> dict[str, Any]:
        self._seq += 1
        record = {
            "ts": round(time.time(), 3),
            "seq": self._seq,
            "run_id": self.run_id,
            "parent_run_id": self.parent_run_id,
            "kind": kind,
            **data,
        }
        self.events.append(record)
        if self.path is not None:
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, default=str, ensure_ascii=False) + "\n")
        return record

    def child(self) -> "Tracer":
        """A tracer for a subagent: same file, its own run id, linked to this run."""
        return Tracer(path=self.path, parent_run_id=self.run_id, events=self.events)

    def kinds(self) -> list[str]:
        return [e["kind"] for e in self.events]


def read_trace(path: str | Path) -> list[dict[str, Any]]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def summarize(events: list[dict[str, Any]]) -> dict[str, Any]:
    kinds = Counter(e["kind"] for e in events)
    tools = Counter(e["tool"] for e in events if e["kind"] == "tool_call")
    errors = [e for e in events if e["kind"] == "tool_result" and e.get("is_error")]
    denied = [e for e in events if e["kind"] == "permission" and not e.get("allowed")]
    input_tokens = sum(e.get("usage", {}).get("input_tokens", 0) for e in events if e["kind"] == "model_call")
    output_tokens = sum(e.get("usage", {}).get("output_tokens", 0) for e in events if e["kind"] == "model_call")
    return {
        "runs": len({e["run_id"] for e in events}),
        "model_calls": kinds.get("model_call", 0),
        "tool_calls": dict(tools),
        "tool_errors": len(errors),
        "permission_denials": len(denied),
        "compactions": kinds.get("compaction", 0),
        "verifications": [e.get("passed") for e in events if e["kind"] == "verification"],
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "stop": next((e.get("reason") for e in reversed(events) if e["kind"] == "run_end"), None),
    }

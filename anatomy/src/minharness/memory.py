"""Term 8 - Agent memory.

What survives between sessions, kept in a plain MEMORY.md a person can read
and edit. The design questions are what gets saved, read back and dropped:

* Save: one entry per key. Saving the same key again supersedes the old entry
  instead of piling up a second, conflicting one.
* Mark provenance: ``verified`` (checked, e.g. tests passed) vs not. Later runs
  are told to re-check unverified notes.
* Read back: a short snapshot in the system prompt, plus ``memory_search``.
* Drop: ``memory_drop`` and ``max_entries`` (oldest go first) keep it small.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .tools import Tool, ToolError, schema

LINE = re.compile(
    r"^- \[(?P<kind>[a-z]+)\] (?P<key>[^:]+): (?P<text>.*) \((?P<day>\d{4}-\d{2}-\d{2}), (?P<status>verified|unverified)\)$"
)
KINDS = ("progress", "decision", "rule", "fact")


@dataclass
class MemoryEntry:
    kind: str
    key: str
    text: str
    day: str
    verified: bool

    def line(self) -> str:
        status = "verified" if self.verified else "unverified"
        return f"- [{self.kind}] {self.key}: {self.text} ({self.day}, {status})"


class FileMemory:
    def __init__(self, path: str | Path, *, max_entries: int = 50) -> None:
        self.path = Path(path)
        self.max_entries = max_entries

    def entries(self) -> list[MemoryEntry]:
        if not self.path.is_file():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            m = LINE.match(line.strip())
            if m:
                out.append(
                    MemoryEntry(m["kind"], m["key"].strip(), m["text"], m["day"], m["status"] == "verified")
                )
        return out

    def _write(self, entries: list[MemoryEntry]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        body = "\n".join(e.line() for e in entries[-self.max_entries :])
        self.path.write_text(f"# Agent memory\n\n{body}\n", encoding="utf-8")

    def save(self, key: str, text: str, *, kind: str = "fact", verified: bool = False) -> MemoryEntry:
        if kind not in KINDS:
            raise ToolError(f"kind must be one of {', '.join(KINDS)}")
        key, text = key.strip().replace(":", "-"), " ".join(text.split())
        entry = MemoryEntry(kind, key, text, date.today().isoformat(), verified)
        kept = [e for e in self.entries() if e.key != key]  # supersede, don't duplicate
        self._write(kept + [entry])
        return entry

    def drop(self, key: str) -> bool:
        entries = self.entries()
        kept = [e for e in entries if e.key != key]
        self._write(kept)
        return len(kept) != len(entries)

    def search(self, query: str) -> list[MemoryEntry]:
        q = query.lower()
        return [e for e in self.entries() if q in e.key.lower() or q in e.text.lower()]

    def snapshot(self, limit: int = 10) -> str:
        entries = self.entries()
        rules = [e for e in entries if e.kind == "rule"]
        others = [e for e in entries if e.kind != "rule"][-limit:]
        return "\n".join(e.line() for e in rules + others)

    def tools(self) -> list[Tool]:
        return [
            Tool(
                "memory_save",
                "Save or replace one note for future sessions: progress, a decision, a rule, or a fact.",
                schema(
                    {
                        "key": {"type": "string", "description": "Short stable key; saving it again replaces the note"},
                        "text": {"type": "string"},
                        "kind": {"type": "string", "enum": list(KINDS)},
                        "verified": {"type": "boolean", "description": "True only if you checked it"},
                    },
                    required=["key", "text", "kind"],
                ),
                lambda a: self.save(a["key"], a["text"], kind=a["kind"], verified=a.get("verified", False)).line(),
            ),
            Tool(
                "memory_search",
                "Search notes saved by earlier sessions by keyword; returns matching lines.",
                schema({"query": {"type": "string"}}),
                lambda a: "\n".join(e.line() for e in self.search(a["query"])) or "(no matches)",
                read_only=True,
            ),
            Tool(
                "memory_drop",
                "Delete a saved note by key when it is wrong or no longer useful.",
                schema({"key": {"type": "string"}}),
                lambda a: "dropped" if self.drop(a["key"]) else "no such key",
            ),
        ]

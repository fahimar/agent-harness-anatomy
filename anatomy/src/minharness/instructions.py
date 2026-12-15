"""Term 5 - Instruction file.

AGENTS.md (or CLAUDE.md) is loaded into every session's system prompt. Since
it costs tokens on every call, keep it a short index: the commands to build
and test, the hard rules, and pointers to deeper docs the agent can read when
it needs them. ``load_instructions`` warns when the file outgrows that role.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

INSTRUCTION_FILES = ("AGENTS.md", "CLAUDE.md")


@dataclass
class Instructions:
    text: str
    sources: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def load_instructions(
    workspace: str | Path,
    *,
    global_file: Optional[str | Path] = None,
    max_chars: int = 6_000,
) -> Instructions:
    """Global file first, then the workspace's own file(s); the workspace speaks last."""
    candidates: list[tuple[str, Path]] = []
    if global_file is not None:
        candidates.append(("global", Path(global_file)))
    for name in INSTRUCTION_FILES:
        candidates.append(("project", Path(workspace) / name))

    blocks: list[str] = []
    result = Instructions(text="")
    for label, path in candidates:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            continue
        if len(text) > max_chars:
            result.warnings.append(
                f"{path.name} is {len(text)} characters; clipped to {max_chars}. "
                "Move detail into docs and link to it."
            )
            text = text[:max_chars] + "\n[... clipped ...]"
        blocks.append(f"<{label} {path.name}>\n{text}\n</{label} {path.name}>")
        result.sources.append(str(path))
    result.text = "\n\n".join(blocks)
    return result

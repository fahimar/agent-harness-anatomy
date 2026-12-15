"""Model interface shared by the scripted (offline) model and the Anthropic adapter.

Messages use the Anthropic Messages API shape on purpose: a list of
``{"role": "user" | "assistant", "content": [blocks]}`` where blocks are
``text``, ``tool_use`` and ``tool_result`` dicts. Keeping one shape everywhere
means the loop never translates history, so it can stay append-only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

Block = dict[str, Any]
Message = dict[str, Any]


@dataclass
class ModelResponse:
    """One model call's output."""

    content: list[Block]
    # "end_turn" | "tool_use" | "max_tokens" | "refusal" (Anthropic stop reasons)
    stop_reason: str
    usage: dict[str, int] = field(default_factory=dict)
    model: str = ""

    @property
    def tool_uses(self) -> list[Block]:
        return [b for b in self.content if b.get("type") == "tool_use"]

    @property
    def text(self) -> str:
        return "\n".join(b["text"] for b in self.content if b.get("type") == "text").strip()


class Model(Protocol):
    """Anything that can take a frozen system prompt, history and tool definitions."""

    name: str

    def complete(
        self, *, system: str, messages: list[Message], tools: list[dict[str, Any]]
    ) -> ModelResponse: ...

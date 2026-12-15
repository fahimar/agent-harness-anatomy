"""A deterministic, offline model for demos and tests.

It replays a list of prepared turns. A turn can also be a function of the
history it receives, which lets a test react to what the harness sent.
"""

from __future__ import annotations

import copy
import itertools
from typing import Any, Callable, Union

from .base import Block, Message, ModelResponse

Step = Union[ModelResponse, Callable[[list[Message]], ModelResponse]]

_ids = itertools.count(1)


def text(value: str) -> Block:
    return {"type": "text", "text": value}


def tool_call(name: str, tool_input: dict[str, Any], call_id: str | None = None) -> Block:
    return {
        "type": "tool_use",
        "id": call_id or f"toolu_{next(_ids):04d}",
        "name": name,
        "input": tool_input,
    }


def say(value: str) -> ModelResponse:
    """A final answer with no tool calls."""
    return ModelResponse(content=[text(value)], stop_reason="end_turn")


def act(*calls: Block, note: str | None = None) -> ModelResponse:
    """A turn that calls one or more tools (optionally with a short note first)."""
    content: list[Block] = [text(note)] if note else []
    content.extend(calls)
    return ModelResponse(content=content, stop_reason="tool_use")


class ScriptedModel:
    """Replays ``steps`` in order and records every request it received."""

    def __init__(self, steps: list[Step], name: str = "scripted") -> None:
        self.name = name
        self._steps = list(steps)
        self.requests: list[dict[str, Any]] = []

    def complete(
        self, *, system: str, messages: list[Message], tools: list[dict[str, Any]]
    ) -> ModelResponse:
        self.requests.append(
            {"system": system, "messages": copy.deepcopy(messages), "tools": tools}
        )
        if not self._steps:
            return say("(script finished)")
        step = self._steps.pop(0)
        response = step(messages) if callable(step) else step
        chars = sum(len(str(m.get("content", ""))) for m in messages) + len(system)
        response.usage = response.usage or {
            "input_tokens": chars // 4,
            "output_tokens": len(str(response.content)) // 4,
        }
        response.model = self.name
        return response

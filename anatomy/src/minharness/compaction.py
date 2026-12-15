"""Term 4 - Compaction.

When the estimated context passes ``trigger_tokens``, older turns are replaced
by one summary message and the most recent turns are kept.

Rules this implementation follows, each for a reason:

* Never cut inside a tool round. The kept tail starts at a user message that
  is a real prompt, not a ``tool_result`` answering a call we would drop.
* Strip ``thinking`` blocks from the kept turns. Claude binds a thinking block
  to the exact history before it; once older turns are summarized that history
  is gone, so replaying those blocks can be rejected. Text and tool calls stay.
* Archive what was dropped in the trace. Summaries are lossy, so the full
  record must live somewhere you can go back to.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

from .context import estimate_tokens
from .models.base import Message
from .trace import Tracer

Summarizer = Callable[[list[Message]], str]


def _is_prompt(message: Message) -> bool:
    if message["role"] != "user":
        return False
    content = message["content"]
    if isinstance(content, str):
        return True
    return not any(b.get("type") == "tool_result" for b in content)


def _strip_thinking(message: Message) -> Message:
    content = message["content"]
    if isinstance(content, str):
        return message
    kept = [b for b in content if b.get("type") not in ("thinking", "redacted_thinking")]
    return {**message, "content": kept or [{"type": "text", "text": "(continued)"}]}


def heuristic_summary(messages: list[Message]) -> str:
    """Offline summarizer: keeps the task, every tool call and the latest notes."""
    lines: list[str] = []
    task = next((m for m in messages if _is_prompt(m)), None)
    if task:
        text = task["content"] if isinstance(task["content"], str) else " ".join(
            b.get("text", "") for b in task["content"] if b.get("type") == "text"
        )
        lines.append(f"Task: {text.strip()[:500]}")
    for m in messages:
        if m["role"] != "assistant" or isinstance(m["content"], str):
            continue
        for b in m["content"]:
            if b.get("type") == "tool_use":
                arg = b["input"].get("path") or b["input"].get("argv") or b["input"].get("name") or ""
                lines.append(f"- called {b['name']} {arg}".rstrip())
            elif b.get("type") == "text" and b["text"].strip():
                lines.append(f"- noted: {b['text'].strip()[:200]}")
    return "\n".join(lines[-40:])


SUMMARY_PROMPT = (
    "Summarize this agent session so work can continue from the summary alone. "
    "Keep: the task, decisions and why, files changed, commands run and results, "
    "failing checks, and the next step. Write the summary as text; do not call tools."
)


def model_summarizer(model: Any) -> Summarizer:
    """Use a model as the summarizer (same tools sent, so the prompt says not to call them)."""

    def summarize(messages: list[Message]) -> str:
        request = messages + [{"role": "user", "content": SUMMARY_PROMPT}]
        response = model.complete(system="You write compaction summaries.", messages=request, tools=[])
        return response.text

    return summarize


@dataclass
class CompactionRecord:
    before_tokens: int
    after_tokens: int
    dropped_messages: int
    summary: str


@dataclass
class Compactor:
    trigger_tokens: int = 60_000
    keep_recent_messages: int = 6
    summarizer: Summarizer = heuristic_summary

    def should_compact(self, messages: list[Message], system: str = "") -> bool:
        return estimate_tokens(messages, system) >= self.trigger_tokens

    def boundary(self, messages: list[Message]) -> Optional[int]:
        """Index where the kept tail starts, or None if no safe cut exists."""
        start = max(1, len(messages) - self.keep_recent_messages)
        for i in range(start, len(messages)):
            if _is_prompt(messages[i]):
                return i
        # No real prompt in the tail: cut right after the last complete tool round.
        for i in range(len(messages) - 1, 0, -1):
            if messages[i]["role"] == "assistant" and not any(
                b.get("type") == "tool_use" for b in messages[i]["content"] if isinstance(b, dict)
            ):
                return i + 1 if i + 1 < len(messages) else None
        return None

    def compact(
        self, messages: list[Message], *, system: str = "", tracer: Optional[Tracer] = None
    ) -> tuple[list[Message], Optional[CompactionRecord]]:
        cut = self.boundary(messages)
        if cut is None or cut <= 1:
            return messages, None
        old, tail = messages[:cut], messages[cut:]
        summary = self.summarizer(old)
        tail = [_strip_thinking(m) for m in tail]
        summary_msg: Message = {
            "role": "user",
            "content": [{"type": "text", "text": f"<summary of earlier work>\n{summary}\n</summary of earlier work>"}],
        }
        # The API wants alternating roles; merge the summary into a leading user turn.
        if tail and tail[0]["role"] == "user":
            first = tail[0]
            first_content = (
                [{"type": "text", "text": first["content"]}]
                if isinstance(first["content"], str)
                else first["content"]
            )
            new = [{"role": "user", "content": summary_msg["content"] + first_content}] + tail[1:]
        else:
            new = [summary_msg] + tail
        record = CompactionRecord(
            before_tokens=estimate_tokens(messages, system),
            after_tokens=estimate_tokens(new, system),
            dropped_messages=len(old),
            summary=summary,
        )
        if tracer is not None:
            tracer.event(
                "compaction",
                before_tokens=record.before_tokens,
                after_tokens=record.after_tokens,
                dropped_messages=record.dropped_messages,
                summary=summary,
                archived=old,  # the full log survives in the trace
            )
        return new, record

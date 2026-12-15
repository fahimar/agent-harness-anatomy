"""Claude through the official Anthropic Python SDK (optional dependency).

Install with ``pip install -e ".[anthropic]"`` and sign in with
``ant auth login`` (or set ``ANTHROPIC_API_KEY``). The zero-argument client
picks either one up.

Choices that matter for a harness:

* Adaptive thinking, with depth set by ``output_config.effort``. Claude Opus
  5.5 defaults to ``medium``; we set it explicitly.
* Thinking blocks come back in ``response.content`` and are appended to the
  history unchanged. The API checks that the history before a thinking block
  has not been edited, which is why the loop in ``loop.py`` is append-only and
  why compaction strips thinking from the turns it keeps.
* Server-side refusal fallback is on by default (``fallbacks="default"``): if
  a safety classifier declines, the API re-runs the request on a fallback
  model inside the same call. Pass ``refusal_fallback=False`` to turn it off.
"""

from __future__ import annotations

from typing import Any

from .base import Message, ModelResponse

DEFAULT_MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicModel:
    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        *,
        effort: str = "medium",
        max_tokens: int = 16_000,
        refusal_fallback: bool = True,
        client: Any | None = None,
    ) -> None:
        if client is None:
            try:
                import anthropic
            except ImportError as exc:  # pragma: no cover - exercised manually
                raise RuntimeError(
                    'The Anthropic SDK is not installed. Run: pip install -e ".[anthropic]"'
                ) from exc
            client = anthropic.Anthropic()
        self.client = client
        self.name = model
        self.effort = effort
        self.max_tokens = max_tokens
        self.refusal_fallback = refusal_fallback

    def request(
        self, *, system: str, messages: list[Message], tools: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """The keyword arguments sent to the SDK (kept separate so tests can read them)."""
        kwargs: dict[str, Any] = {
            "model": self.name,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": messages,
            "tools": tools,
            "thinking": {"type": "adaptive"},
            "output_config": {"effort": self.effort},
        }
        if self.refusal_fallback:
            kwargs["betas"] = [FALLBACK_BETA]
            kwargs["fallbacks"] = "default"
        return kwargs

    def complete(
        self, *, system: str, messages: list[Message], tools: list[dict[str, Any]]
    ) -> ModelResponse:
        kwargs = self.request(system=system, messages=messages, tools=tools)
        api = self.client.beta.messages if self.refusal_fallback else self.client.messages
        response = api.create(**kwargs)
        usage = getattr(response, "usage", None)
        return ModelResponse(
            # Keep every block (thinking, fallback markers included) exactly as returned.
            content=[block.model_dump(exclude_none=True) for block in response.content],
            stop_reason=response.stop_reason or "end_turn",
            usage={
                "input_tokens": getattr(usage, "input_tokens", 0) or 0,
                "output_tokens": getattr(usage, "output_tokens", 0) or 0,
            },
            model=getattr(response, "model", self.name),
        )

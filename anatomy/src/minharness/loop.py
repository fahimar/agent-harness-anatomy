"""Term 1 - Agent loop.

    reason -> call tools -> read results -> repeat, until the model stops
    calling tools *and* verification passes, or a budget runs out.

Everything else in this package plugs into this loop:

    context.py      what enters the window (term 3)
    compaction.py   what happens when it fills (term 4)
    permissions.py  gate before every tool call (term 10)
    sandbox.py      where commands run (term 11)
    verify.py       the check before "done" (term 9)
    trace.py        a record of every step (term 12)

The history is append-only: the loop never edits a message once it is sent.
Compaction is the single, explicit exception, and it is recorded in the trace.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from .compaction import Compactor
from .context import ContextCurator
from .models.base import Message, Model, ModelResponse
from .permissions import PermissionPolicy
from .tools import ToolError, ToolRegistry
from .trace import Tracer
from .verify import Verifier, feedback_message


@dataclass
class Budget:
    """Stop conditions. Each lap adds context, so cost needs a ceiling."""

    max_model_calls: int = 30
    max_total_tokens: int = 2_000_000


@dataclass
class RunResult:
    final_text: str
    stop_reason: str  # "done" | "verified" | "verification_failed" | "budget" | "refusal" | "max_tokens"
    model_calls: int
    messages: list[Message] = field(default_factory=list)
    verified: Optional[bool] = None


class Agent:
    def __init__(
        self,
        model: Model,
        tools: ToolRegistry,
        *,
        system: str,
        permissions: PermissionPolicy,
        tracer: Optional[Tracer] = None,
        curator: Optional[ContextCurator] = None,
        compactor: Optional[Compactor] = None,
        verifier: Optional[Verifier] = None,
        budget: Optional[Budget] = None,
    ) -> None:
        self.model = model
        self.tools = tools
        self.system = system  # frozen for the whole run
        self.permissions = permissions
        self.tracer = tracer or Tracer()
        self.curator = curator or ContextCurator()
        self.compactor = compactor
        self.verifier = verifier
        self.budget = budget or Budget()

    # -- one tool call -------------------------------------------------------
    def _execute(self, call: dict[str, Any]) -> dict[str, Any]:
        name, tool_input, call_id = call["name"], call.get("input") or {}, call["id"]
        self.tracer.event("tool_call", tool=name, input=tool_input, call_id=call_id)

        decision = self.permissions.check(name, tool_input)
        self.tracer.event("permission", tool=name, allowed=decision.allowed, mode=decision.mode.value, reason=decision.reason)
        if not decision.allowed:
            output, is_error = f"Permission denied: {decision.reason}. Choose another approach.", True
        else:
            try:
                output, is_error = self.tools.call(name, tool_input), False
            except ToolError as exc:
                output, is_error = str(exc), True
            except Exception as exc:  # a tool crash is a result the model can react to
                output, is_error = f"{type(exc).__name__}: {exc}", True

        full = output if isinstance(output, str) else repr(output)
        self.tracer.event("tool_result", tool=name, call_id=call_id, is_error=is_error, output=full)
        return self.curator.tool_result(call_id, output, is_error=is_error)

    # -- the loop ------------------------------------------------------------
    def run(self, task: str, *, history: Optional[list[Message]] = None) -> RunResult:
        messages: list[Message] = list(history or []) + [{"role": "user", "content": task}]
        definitions = self.tools.definitions()
        self.tracer.event("run_start", task=task, model=getattr(self.model, "name", "?"), tools=sorted(self.tools.tools))

        calls, tokens, attempts = 0, 0, 0
        last: Optional[ModelResponse] = None

        def finish(reason: str, verified: Optional[bool] = None) -> RunResult:
            text = last.text if last else ""
            self.tracer.event("run_end", reason=reason, model_calls=calls, total_tokens=tokens)
            return RunResult(text, reason, calls, messages, verified)

        while True:
            if calls >= self.budget.max_model_calls or tokens >= self.budget.max_total_tokens:
                return finish("budget")

            if self.compactor and self.compactor.should_compact(messages, self.system):
                messages, _ = self.compactor.compact(messages, system=self.system, tracer=self.tracer)

            last = self.model.complete(system=self.system, messages=messages, tools=definitions)
            calls += 1
            tokens += sum(last.usage.values())
            self.tracer.event(
                "model_call",
                n=calls,
                stop_reason=last.stop_reason,
                usage=last.usage,
                text=last.text,
                tool_calls=[c["name"] for c in last.tool_uses],
            )
            messages.append({"role": "assistant", "content": last.content})

            if last.stop_reason == "refusal":
                return finish("refusal")

            if last.tool_uses:
                # All results go back in ONE user message (keeps parallel calls working).
                results = [self._execute(call) for call in last.tool_uses]
                messages.append({"role": "user", "content": results})
                continue

            if last.stop_reason == "max_tokens":
                return finish("max_tokens")

            # The model thinks it is done. Is it?
            if self.verifier is None:
                return finish("done")
            attempts += 1
            check = self.verifier.check()
            self.tracer.event("verification", attempt=attempts, passed=check.passed, details=check.details)
            if check.passed:
                return finish("verified", verified=True)
            if attempts >= self.verifier.max_attempts:
                return finish("verification_failed", verified=False)
            messages.append(
                {"role": "user", "content": feedback_message(check, attempts, self.verifier.max_attempts)}
            )

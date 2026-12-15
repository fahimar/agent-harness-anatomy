"""Term 7 - Subagent.

A child agent with its own context window and its own (smaller) tool set.
The parent calls ``delegate``; the child reads as much as it needs, and only
its final answer comes back as one tool result. The parent's context stays
clean, and the child cannot do more than its tools and the same permission
policy allow. Its steps land in the same trace under its own run id.
"""

from __future__ import annotations

from typing import Callable

from .context import ContextCurator, build_system_prompt
from .loop import Agent, Budget
from .models.base import Model
from .permissions import PermissionPolicy
from .tools import Tool, ToolRegistry, schema
from .trace import Tracer

CHILD_RULES = """You are a subagent. Do the one task you are given with your tools, then reply with a short,
self-contained answer. Your reply is all the parent agent will see, so include the facts it needs."""


def delegate_tool(
    *,
    model_factory: Callable[[], Model],
    tools: ToolRegistry,
    permissions: PermissionPolicy,
    tracer: Tracer,
    max_answer_chars: int = 2_000,
    budget: Budget | None = None,
) -> Tool:
    child_tools = tools.subset(read_only=True)  # least privilege by default

    def run_child(args: dict) -> str:
        child_tracer = tracer.child()
        child = Agent(
            model_factory(),
            child_tools,
            system=build_system_prompt(base=CHILD_RULES),
            permissions=permissions,
            tracer=child_tracer,
            curator=ContextCurator(max_tool_result_chars=8_000),
            budget=budget or Budget(max_model_calls=10),
        )
        result = child.run(args["task"])
        answer = result.final_text or f"(subagent stopped: {result.stop_reason})"
        return answer[:max_answer_chars]

    return Tool(
        "delegate",
        "Hand a self-contained read-only sub-task (e.g. survey files, summarize tests) to a subagent "
        "with its own context window. Returns only its final answer.",
        schema({"task": {"type": "string", "description": "Everything the subagent needs to know"}}),
        run_child,
        read_only=True,
    )

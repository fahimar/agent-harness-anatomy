"""Term 7: subagents."""

from minharness import Agent, ToolRegistry, Tracer, delegate_tool
from minharness.builtins import workspace_tools
from minharness.models import ScriptedModel, act, say, tool_call


def test_child_has_its_own_context_and_returns_only_its_answer(sandbox, allow_all):
    tracer = Tracer()
    tools = ToolRegistry().add(*workspace_tools(sandbox))
    child = ScriptedModel([act(tool_call("read_file", {"path": "hello.txt"})), say("The file says hello.")])
    tools.add(delegate_tool(model_factory=lambda: child, tools=tools, permissions=allow_all, tracer=tracer))
    parent = ScriptedModel([act(tool_call("delegate", {"task": "What does hello.txt say?"})), say("ok")])

    Agent(parent, tools, system="parent", permissions=allow_all, tracer=tracer).run("go")

    # The parent only ever sees the child's final answer, never the file it read.
    result = parent.requests[1]["messages"][-1]["content"][0]["content"]
    assert "The file says hello." in result
    assert "hello\n" not in str(parent.requests[1]["messages"]).replace("The file says hello.", "")
    # The child started with a fresh context and a read-only tool set.
    assert child.requests[0]["messages"] == [{"role": "user", "content": "What does hello.txt say?"}]
    assert {t["name"] for t in child.requests[0]["tools"]} == {"read_file", "list_files"}
    # Its steps are in the same trace under a linked run id.
    sub = [e for e in tracer.events if e["parent_run_id"]]
    assert sub and all(e["parent_run_id"] == tracer.run_id for e in sub)

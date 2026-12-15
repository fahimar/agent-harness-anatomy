"""Term 12: trace."""

from minharness import Agent, read_trace, summarize
from minharness.models import ScriptedModel, say


def test_every_step_is_one_json_line(tracer, allow_all):
    from minharness import ToolRegistry

    Agent(ScriptedModel([say("hi")]), ToolRegistry(), system="s", permissions=allow_all, tracer=tracer).run("go")
    events = read_trace(tracer.path)
    assert [e["kind"] for e in events] == ["run_start", "model_call", "run_end"]
    assert [e["seq"] for e in events] == [1, 2, 3]
    assert all(e["run_id"] == tracer.run_id for e in events)


def test_summary_is_what_you_check_first(tracer):
    tracer.event("model_call", usage={"input_tokens": 10, "output_tokens": 5})
    tracer.event("tool_call", tool="read_file")
    tracer.event("tool_result", tool="read_file", is_error=True)
    tracer.event("permission", tool="x", allowed=False)
    tracer.event("run_end", reason="budget")
    s = summarize(read_trace(tracer.path))
    assert s["input_tokens"] == 10 and s["tool_errors"] == 1
    assert s["permission_denials"] == 1 and s["stop"] == "budget"

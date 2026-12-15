"""Term 1: the agent loop."""

from minharness import Agent, Budget, Tool, ToolRegistry, schema
from minharness.models import ModelResponse, ScriptedModel, act, say, tool_call


def echo_registry(calls: list) -> ToolRegistry:
    def echo(args):
        calls.append(args["text"])
        return f"echo: {args['text']}"

    return ToolRegistry().add(Tool("echo", "Repeat the given text back to the caller.", schema({"text": {"type": "string"}}), echo))


def test_loop_runs_tools_until_the_model_stops(allow_all, tracer):
    seen: list = []
    model = ScriptedModel([act(tool_call("echo", {"text": "hi"})), say("done")])
    result = Agent(model, echo_registry(seen), system="s", permissions=allow_all, tracer=tracer).run("go")

    assert result.stop_reason == "done"
    assert result.final_text == "done"
    assert seen == ["hi"]
    assert result.model_calls == 2
    # second request saw the tool result
    last_user = model.requests[1]["messages"][-1]
    assert last_user["role"] == "user" and last_user["content"][0]["type"] == "tool_result"


def test_parallel_tool_results_return_in_one_message(allow_all):
    model = ScriptedModel([act(tool_call("echo", {"text": "a"}), tool_call("echo", {"text": "b"})), say("ok")])
    result = Agent(model, echo_registry([]), system="s", permissions=allow_all).run("go")
    results = result.messages[2]["content"]
    assert [b["type"] for b in results] == ["tool_result", "tool_result"]


def test_history_is_append_only(allow_all):
    model = ScriptedModel([act(tool_call("echo", {"text": "a"})), act(tool_call("echo", {"text": "b"})), say("ok")])
    Agent(model, echo_registry([]), system="s", permissions=allow_all).run("go")
    first, second = model.requests[0]["messages"], model.requests[1]["messages"]
    assert second[: len(first)] == first


def test_budget_stops_a_runaway_loop(allow_all):
    model = ScriptedModel([act(tool_call("echo", {"text": "again"})) for _ in range(10)])
    result = Agent(model, echo_registry([]), system="s", permissions=allow_all, budget=Budget(max_model_calls=3)).run("go")
    assert result.stop_reason == "budget"
    assert result.model_calls == 3


def test_refusal_stops_the_run(allow_all):
    model = ScriptedModel([ModelResponse(content=[], stop_reason="refusal")])
    assert Agent(model, ToolRegistry(), system="s", permissions=allow_all).run("go").stop_reason == "refusal"


def test_unknown_tool_becomes_an_error_result_not_a_crash(allow_all):
    model = ScriptedModel([act(tool_call("nope", {})), say("recovered")])
    result = Agent(model, ToolRegistry(), system="s", permissions=allow_all).run("go")
    assert result.messages[2]["content"][0]["is_error"] is True
    assert result.final_text == "recovered"

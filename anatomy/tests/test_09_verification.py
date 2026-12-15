"""Term 9: verification loop."""

from minharness import Agent, CommandVerifier, ToolRegistry, VerificationResult
from minharness.builtins import workspace_tools
from minharness.models import ScriptedModel, act, say, tool_call


class Flaky:
    max_attempts = 3

    def __init__(self, results):
        self.results = list(results)

    def check(self):
        return self.results.pop(0)


def test_failure_goes_back_to_the_model(allow_all):
    model = ScriptedModel([say("done?"), say("now done")])
    verifier = Flaky([VerificationResult(False, "1 failed"), VerificationResult(True, "ok")])
    result = Agent(model, ToolRegistry(), system="s", permissions=allow_all, verifier=verifier).run("go")
    assert result.stop_reason == "verified" and result.verified
    feedback = model.requests[1]["messages"][-1]["content"]
    assert "Verification failed" in feedback and "1 failed" in feedback


def test_gives_up_after_max_attempts(allow_all):
    model = ScriptedModel([say("done?")] * 5)
    verifier = Flaky([VerificationResult(False, "no")] * 5)
    result = Agent(model, ToolRegistry(), system="s", permissions=allow_all, verifier=verifier).run("go")
    assert result.stop_reason == "verification_failed" and result.model_calls == 3


def test_command_verifier_runs_real_tests(sandbox, allow_all):
    (sandbox.root / "test_x.py").write_text("from x import f\n\ndef test_f():\n    assert f() == 2\n")
    (sandbox.root / "x.py").write_text("def f():\n    return 1\n")
    fixed = "def f():\n    return 2\n"
    model = ScriptedModel([say("done"), act(tool_call("write_file", {"path": "x.py", "content": fixed})), say("fixed")])
    tools = ToolRegistry().add(*workspace_tools(sandbox))
    result = Agent(model, tools, system="s", permissions=allow_all, verifier=CommandVerifier(sandbox)).run("make f return 2")
    assert result.stop_reason == "verified"

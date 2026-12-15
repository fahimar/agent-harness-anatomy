"""End to end: the offline demo touches all 12 terms. Plus the Claude adapter's request shape."""

from types import SimpleNamespace

from minharness import build_agent, summarize
from minharness import demo
from minharness.cli import main
from minharness.models.anthropic_model import AnthropicModel


def test_demo_run_is_verified_and_uses_every_part(tmp_path):
    ws = demo.fresh_workspace(tmp_path / "ws")
    parts = build_agent(ws, demo.main_script(), child_model_factory=demo.child_script,
                        approver=lambda t, i: True, trace_path=tmp_path / "t.jsonl", compactor=demo.demo_compactor())
    result = parts.agent.run(demo.TASK)

    assert result.stop_reason == "verified"
    assert "if not values" in (ws / "calc.py").read_text()
    assert "AGENTS.md" in parts.agent.system                                # 5
    s = summarize(parts.tracer.events)
    assert {"load_skill", "delegate", "memory_save", "run_command"} <= set(s["tool_calls"])  # 2 6 7 8 11
    assert s["compactions"] >= 1                                              # 4
    assert s["verifications"] == [False, True]                                # 9
    assert s["permission_denials"] == 1                                       # 10 (.env)
    assert s["runs"] == 2                                                     # 1 + 7 + 12
    assert parts.memory.search("average")[0].verified                         # 8


def test_cli_demo_exit_code(tmp_path, capsys):
    assert main(["demo", "--workspace", str(tmp_path / "ws")]) == 0
    assert "result: verified" in capsys.readouterr().out


class FakeBlock:
    def __init__(self, **kw):
        self.kw = kw

    def model_dump(self, exclude_none=True):
        return dict(self.kw)


def test_anthropic_adapter_request_and_parsing():
    sent = {}

    def create(**kwargs):
        sent.update(kwargs)
        return SimpleNamespace(
            content=[FakeBlock(type="thinking", thinking="", signature="s"),
                     FakeBlock(type="tool_use", id="toolu_1", name="read_file", input={"path": "a"})],
            stop_reason="tool_use", model="claude-opus-5-5",
            usage=SimpleNamespace(input_tokens=12, output_tokens=3),
        )

    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
    model = AnthropicModel(client=client, effort="high")
    resp = model.complete(system="sys", messages=[{"role": "user", "content": "hi"}], tools=[])

    assert sent["model"] == "claude-opus-5-5"
    assert sent["thinking"] == {"type": "adaptive"}
    assert sent["output_config"] == {"effort": "high"}
    assert sent["fallbacks"] == "default" and sent["betas"] == ["server-side-fallback-2026-07-01"]
    assert "temperature" not in sent and "tool_choice" not in sent
    assert resp.content[0]["type"] == "thinking"  # passed back unchanged
    assert resp.tool_uses[0]["name"] == "read_file" and resp.usage["input_tokens"] == 12

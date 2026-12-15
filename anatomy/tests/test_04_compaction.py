"""Term 4: compaction."""

from minharness import Compactor


def tool_round(i):
    return [
        {"role": "assistant", "content": [
            {"type": "thinking", "thinking": "", "signature": f"sig{i}"},
            {"type": "tool_use", "id": f"t{i}", "name": "read_file", "input": {"path": f"f{i}.py"}},
        ]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": "x" * 400}]},
    ]


def history():
    msgs = [{"role": "user", "content": "Fix the bug"}]
    for i in range(6):
        msgs += tool_round(i)
    msgs += [{"role": "assistant", "content": [{"type": "text", "text": "done"}]},
             {"role": "user", "content": "Verification failed, try again"}]
    for i in range(6, 8):
        msgs += tool_round(i)
    return msgs


def test_triggers_on_size():
    assert Compactor(trigger_tokens=100).should_compact(history())
    assert not Compactor(trigger_tokens=10**9).should_compact(history())


def test_never_cuts_inside_a_tool_round(tracer):
    msgs = history()
    new, record = Compactor(trigger_tokens=100, keep_recent_messages=6).compact(msgs, tracer=tracer)
    assert record is not None and record.after_tokens < record.before_tokens
    # first message is the summary merged with a real prompt, never an orphan tool_result
    assert new[0]["role"] == "user"
    assert not any(b.get("type") == "tool_result" for b in new[0]["content"])
    assert "summary of earlier work" in new[0]["content"][0]["text"]
    # every tool_result still has its tool_use
    uses = {b["id"] for m in new if m["role"] == "assistant" for b in m["content"] if b.get("type") == "tool_use"}
    results = {b["tool_use_id"] for m in new if m["role"] == "user" and isinstance(m["content"], list)
               for b in m["content"] if b.get("type") == "tool_result"}
    assert results <= uses


def test_kept_turns_lose_thinking_but_keep_tool_calls():
    new, _ = Compactor(trigger_tokens=100, keep_recent_messages=6).compact(history())
    blocks = [b for m in new if m["role"] == "assistant" for b in m["content"]]
    assert not any(b["type"] == "thinking" for b in blocks)
    assert any(b["type"] == "tool_use" for b in blocks)


def test_dropped_turns_are_archived_in_the_trace(tracer):
    msgs = history()
    Compactor(trigger_tokens=100, keep_recent_messages=6).compact(msgs, tracer=tracer)
    event = tracer.events[-1]
    assert event["kind"] == "compaction"
    assert event["archived"] == msgs[: event["dropped_messages"]]
    assert "Task: Fix the bug" in event["summary"]

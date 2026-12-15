"""Term 2: tool definitions."""

import pytest

from minharness import Tool, ToolError, ToolRegistry, schema


def make(name="add", description="Add two integers and return the sum."):
    return Tool(name, description, schema({"a": {"type": "integer"}, "b": {"type": "integer"}}), lambda x: x["a"] + x["b"])


def test_definition_is_what_the_model_sees():
    d = make().definition()
    assert set(d) == {"name", "description", "input_schema"}
    assert d["input_schema"]["additionalProperties"] is False


def test_input_is_validated_against_the_schema():
    reg = ToolRegistry().add(make())
    assert reg.call("add", {"a": 1, "b": 2}) == 3
    with pytest.raises(ToolError, match="Invalid input"):
        reg.call("add", {"a": "1", "b": 2})
    with pytest.raises(ToolError, match="Invalid input"):
        reg.call("add", {"a": 1, "b": 2, "c": 3})


def test_duplicate_names_are_rejected():
    with pytest.raises(ValueError):
        ToolRegistry().add(make(), make())


def test_lint_flags_confusing_tool_sets():
    reg = ToolRegistry().add(make("add"), make("plus"), make("bad name!", "Short."))
    warnings = " ".join(reg.lint(max_tools=2))
    assert "3 tools" in warnings
    assert "duplicates add" in warnings
    assert "too short" in warnings
    assert "name must match" in warnings


def test_definitions_have_stable_order():
    reg = ToolRegistry().add(make("zeta"), make("alpha", "Alpha adds two integers together."))
    assert [d["name"] for d in reg.definitions()] == ["alpha", "zeta"]

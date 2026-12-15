"""Term 5: instruction files."""

from minharness import load_instructions


def test_loads_agents_and_claude_md(tmp_path):
    (tmp_path / "AGENTS.md").write_text("Run `make test`.")
    (tmp_path / "CLAUDE.md").write_text("Never push to main.")
    ins = load_instructions(tmp_path)
    assert "make test" in ins.text and "Never push" in ins.text
    assert len(ins.sources) == 2


def test_global_file_comes_first(tmp_path):
    g = tmp_path / "global.md"
    g.write_text("GLOBAL")
    (tmp_path / "AGENTS.md").write_text("PROJECT")
    text = load_instructions(tmp_path, global_file=g).text
    assert text.index("GLOBAL") < text.index("PROJECT")


def test_long_file_is_clipped_with_a_warning(tmp_path):
    (tmp_path / "AGENTS.md").write_text("x" * 10_000)
    ins = load_instructions(tmp_path, max_chars=1_000)
    assert ins.warnings and len(ins.text) < 1_200


def test_missing_files_are_fine(tmp_path):
    assert load_instructions(tmp_path).text == ""

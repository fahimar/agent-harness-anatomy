"""Term 8: agent memory."""

from minharness import FileMemory


def test_save_supersedes_instead_of_duplicating(tmp_path):
    mem = FileMemory(tmp_path / "MEMORY.md")
    mem.save("db", "uses sqlite", kind="fact")
    mem.save("db", "moved to postgres", kind="decision", verified=True)
    entries = mem.entries()
    assert len(entries) == 1
    assert entries[0].text == "moved to postgres" and entries[0].verified


def test_persists_as_readable_markdown(tmp_path):
    path = tmp_path / "MEMORY.md"
    FileMemory(path).save("tests", "run with pytest -q", kind="rule")
    assert "- [rule] tests: run with pytest -q" in path.read_text()
    assert FileMemory(path).search("pytest")[0].key == "tests"


def test_drop_and_cap(tmp_path):
    mem = FileMemory(tmp_path / "MEMORY.md", max_entries=3)
    for i in range(5):
        mem.save(f"k{i}", f"v{i}")
    assert [e.key for e in mem.entries()] == ["k2", "k3", "k4"]
    assert mem.drop("k3") and not mem.drop("k3")


def test_snapshot_puts_rules_first(tmp_path):
    mem = FileMemory(tmp_path / "MEMORY.md")
    mem.save("a", "fact a")
    mem.save("r", "always run tests", kind="rule")
    assert mem.snapshot().splitlines()[0].startswith("- [rule]")


def test_memory_tools(tmp_path):
    tools = {t.name: t for t in FileMemory(tmp_path / "M.md").tools()}
    tools["memory_save"].fn({"key": "x", "text": "y", "kind": "progress"})
    assert "x" in tools["memory_search"].fn({"query": "y"})
    assert tools["memory_search"].read_only and not tools["memory_save"].read_only

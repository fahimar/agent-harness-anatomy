from pathlib import Path

import pytest

from minharness import LocalSandbox, PermissionPolicy, Mode, Tracer


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    (tmp_path / "hello.txt").write_text("hello\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def sandbox(workspace: Path) -> LocalSandbox:
    return LocalSandbox(workspace, timeout_s=20)


@pytest.fixture
def allow_all() -> PermissionPolicy:
    return PermissionPolicy(default=Mode.ALLOW)


@pytest.fixture
def tracer(tmp_path: Path) -> Tracer:
    return Tracer(path=tmp_path / "trace.jsonl")

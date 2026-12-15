"""Term 11: sandbox."""

import os

import pytest

from minharness import DockerSandbox, LocalSandbox, SandboxError


def test_paths_cannot_escape(sandbox, tmp_path):
    for bad in ("../outside.txt", "/etc/passwd", "a/../../x"):
        with pytest.raises(SandboxError):
            sandbox.resolve(bad)


def test_symlink_escape_is_blocked(sandbox, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside") / "secret.txt"
    outside.write_text("secret")
    (sandbox.root / "link.txt").symlink_to(outside)
    with pytest.raises(SandboxError):
        sandbox.read("link.txt")


def test_only_allow_listed_programs_run(sandbox):
    with pytest.raises(SandboxError, match="not allowed"):
        sandbox.run(["rm", "-rf", "."])


def test_no_shell_so_no_injection(sandbox):
    result = sandbox.run(["echo", "hi; touch pwned"])
    assert "hi; touch pwned" in result.output
    assert not (sandbox.root / "pwned").exists()


def test_secrets_do_not_reach_commands(sandbox, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-secret")
    result = sandbox.run(["python", "-c", "import os; print(os.environ.get('ANTHROPIC_API_KEY'))"])
    assert "sk-test-secret" not in result.output and "None" in result.output


def test_timeout(workspace):
    result = LocalSandbox(workspace, timeout_s=1).run(["python", "-c", "import time; time.sleep(5)"])
    assert result.timed_out and not result.ok


def test_docker_command_has_no_network(workspace):
    argv = DockerSandbox(workspace).docker_argv(["python", "-m", "pytest"])
    assert argv[argv.index("--network") + 1] == "none"
    assert f"{workspace.resolve()}:/work" in argv and "--cap-drop" in argv

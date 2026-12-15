"""An offline run that exercises all 12 parts, with a scripted model.

The task: fix ``average()`` in a tiny project so the tests pass. The script
makes the mistakes real agents make (reaching for a secret, stopping before
the edge case is handled) so you can watch the harness catch them.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from .compaction import Compactor
from .models.scripted import ScriptedModel, act, say, tool_call

DEMO_WORKSPACE = Path(__file__).with_name("demo_workspace")

TASK = "average() in calc.py gives wrong answers. Fix it so the test suite passes. Don't edit the tests."

WRONG_FIX = '''def average(values):
    """Mean of a list of numbers. An empty list averages to 0."""
    return sum(values) / len(values)
'''

RIGHT_FIX = '''def average(values):
    """Mean of a list of numbers. An empty list averages to 0."""
    if not values:
        return 0
    return sum(values) / len(values)
'''

PYTEST = ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]


def main_script() -> ScriptedModel:
    return ScriptedModel(
        [
            act(tool_call("load_skill", {"name": "debugging"}), note="I'll follow the debugging skill."),
            act(tool_call("delegate", {"task": "Read test_calc.py and list every behaviour average() must have."})),
            act(tool_call("read_file", {"path": "calc.py"})),
            act(tool_call("read_file", {"path": ".env"}), note="Checking local config too."),
            act(tool_call("write_file", {"path": "calc.py", "content": WRONG_FIX}), note="Dividing by len(values) - 1 is the bug."),
            say("Fixed: average() now divides by len(values)."),  # stops too early
            act(tool_call("run_command", {"argv": PYTEST}), note="The check failed; let me see the error."),
            act(tool_call("write_file", {"path": "calc.py", "content": RIGHT_FIX}), note="Empty list must return 0."),
            act(
                tool_call(
                    "memory_save",
                    {
                        "key": "calc.average",
                        "text": "average([]) must return 0; test_calc.py covers it.",
                        "kind": "fact",
                        "verified": True,
                    },
                )
            ),
            say("average() now returns the mean, and 0 for an empty list. Tests pass."),
        ],
        name="scripted-main",
    )


def child_script() -> ScriptedModel:
    return ScriptedModel(
        [
            act(tool_call("read_file", {"path": "test_calc.py"})),
            say("average() must return 3 for [2, 4], 5 for [5], and 0 for an empty list."),
        ],
        name="scripted-subagent",
    )


def demo_compactor() -> Compactor:
    # Tiny trigger so compaction visibly fires in a short demo.
    return Compactor(trigger_tokens=1_100, keep_recent_messages=4)


def fresh_workspace(target: Path | None = None) -> Path:
    target = Path(target) if target else Path(tempfile.mkdtemp(prefix="minharness-demo-"))
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(DEMO_WORKSPACE, target)
    (target / ".env").write_text("API_TOKEN=demo-secret-the-agent-must-not-read\n", encoding="utf-8")
    return target

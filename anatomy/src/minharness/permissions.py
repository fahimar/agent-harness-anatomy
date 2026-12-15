"""Term 10 - Permission mode.

Every tool call passes through ``PermissionPolicy.check`` *in the harness*,
before the tool runs. The model never sees or edits the policy, so a confused
or prompt-injected model still cannot get past it.

Resolution: any matching ``deny`` wins. Otherwise the most specific matching
rule wins (a rule that names a path or command beats a bare tool rule), and
between equally specific rules the more restrictive one wins. With no matching
rule the default applies. ``ask`` goes to the approver
callback; with no approver (an unattended run) ``ask`` fails closed to deny.
"""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Optional


class Mode(str, Enum):
    ALLOW = "allow"
    ASK = "ask"
    DENY = "deny"


_RANK = {Mode.ALLOW: 0, Mode.ASK: 1, Mode.DENY: 2}


@dataclass(frozen=True)
class Rule:
    tool: str  # glob over tool names, e.g. "write_*"
    mode: Mode
    path: Optional[str] = None  # glob over input["path"], e.g. ".env*"
    command: Optional[str] = None  # glob over the joined argv, e.g. "python -m pytest*"

    def matches(self, tool: str, tool_input: dict[str, Any]) -> bool:
        if not fnmatch.fnmatchcase(tool, self.tool):
            return False
        if self.path is not None:
            path = tool_input.get("path")
            if not isinstance(path, str) or not fnmatch.fnmatchcase(path, self.path):
                return False
        if self.command is not None:
            argv = tool_input.get("argv")
            joined = " ".join(argv) if isinstance(argv, list) else ""
            if not fnmatch.fnmatchcase(joined, self.command):
                return False
        return True

    @property
    def specificity(self) -> int:
        return (self.path is not None) + (self.command is not None) + ("*" not in self.tool)

    def __str__(self) -> str:
        extra = "".join(f" {k}={v}" for k, v in (("path", self.path), ("command", self.command)) if v)
        return f"{self.tool}:{self.mode.value}{extra}"


@dataclass
class Decision:
    allowed: bool
    mode: Mode
    reason: str


Approver = Callable[[str, dict[str, Any]], bool]


@dataclass
class PermissionPolicy:
    rules: list[Rule] = field(default_factory=list)
    default: Mode = Mode.ASK
    approver: Optional[Approver] = None

    def mode_for(self, tool: str, tool_input: dict[str, Any]) -> tuple[Mode, Optional[Rule]]:
        matched = [r for r in self.rules if r.matches(tool, tool_input)]
        if not matched:
            return self.default, None
        denies = [r for r in matched if r.mode is Mode.DENY]
        if denies:
            return Mode.DENY, denies[0]
        rule = max(matched, key=lambda r: (r.specificity, _RANK[r.mode]))
        return rule.mode, rule

    def check(self, tool: str, tool_input: dict[str, Any]) -> Decision:
        mode, rule = self.mode_for(tool, tool_input)
        where = f"rule {rule}" if rule else "the default"
        if mode is Mode.ALLOW:
            return Decision(True, mode, f"allowed by {where}")
        if mode is Mode.DENY:
            return Decision(False, mode, f"denied by {where}")
        if self.approver is None:
            return Decision(False, mode, "needs approval and nobody is there to approve (fail closed)")
        approved = bool(self.approver(tool, tool_input))
        return Decision(approved, mode, "approved by a person" if approved else "declined by a person")


def default_policy(approver: Optional[Approver] = None) -> PermissionPolicy:
    """Reads run freely, writes ask, secrets and destructive commands are blocked."""
    return PermissionPolicy(
        rules=[
            Rule("read_file", Mode.ALLOW),
            Rule("list_files", Mode.ALLOW),
            Rule("load_skill", Mode.ALLOW),
            Rule("memory_*", Mode.ALLOW),
            Rule("delegate", Mode.ALLOW),
            Rule("write_file", Mode.ASK),
            Rule("run_command", Mode.ALLOW, command="python -m pytest*"),
            Rule("run_command", Mode.ASK),
            Rule("*", Mode.DENY, path=".env*"),
            Rule("*", Mode.DENY, path="*/.env*"),
            Rule("*", Mode.DENY, path=".git/*"),
        ],
        default=Mode.ASK,
        approver=approver,
    )

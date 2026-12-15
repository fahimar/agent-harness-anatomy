"""Term 9 - Verification loop.

Agents often stop before the work is done. So "done" is not the model saying
so: when the model ends its turn, the harness runs an independent check (here,
the test suite in the sandbox). A failure goes back to the model as a new user
message and the loop continues, up to ``max_attempts``.

A second, model-based reviewer can be plugged in the same way: anything with
a ``check() -> VerificationResult`` works.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .sandbox import LocalSandbox


@dataclass
class VerificationResult:
    passed: bool
    details: str


class Verifier(Protocol):
    max_attempts: int

    def check(self) -> VerificationResult: ...


@dataclass
class CommandVerifier:
    sandbox: LocalSandbox
    argv: list[str] = field(
        default_factory=lambda: ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    )
    max_attempts: int = 3
    max_detail_chars: int = 3_000

    def check(self) -> VerificationResult:
        result = self.sandbox.run(self.argv)
        details = result.output[-self.max_detail_chars :]
        if result.timed_out:
            details = "The check timed out.\n" + details
        return VerificationResult(passed=result.ok, details=details)


def feedback_message(result: VerificationResult, attempt: int, max_attempts: int) -> str:
    return (
        f"Verification failed (attempt {attempt} of {max_attempts}). "
        "The task is not done yet. Fix the problem, then finish again.\n\n"
        f"<check_output>\n{result.details}\n</check_output>"
    )

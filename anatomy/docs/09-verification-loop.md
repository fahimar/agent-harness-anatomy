# 9. Verification loop

*Group: Checks and guardrails* · [back to the overview](../README.md)

## What it is

An objective check that runs when the model says it is done. If the check fails, its output goes back to the model and the loop continues.

## Why it matters

Models often report success early. A test run turns "I fixed it" into something you can rely on.

## How it goes wrong

- Checks the model can edit, such as tests it is allowed to rewrite.
- No attempt limit, so a hopeless run loops forever.
- Feeding back the whole log instead of the failing part.

## In minharness

`verify.py`: `CommandVerifier` runs pytest in the sandbox with a fixed number of attempts; `loop.py` turns a failure into a feedback message and stops with `verified` or `verification_failed`.

## In OpenWorker

Verifier roles in `harness/runtime/src/agent_team.rs` (team verification) and the reviewer models in `coworker/reviewer.py` and `coworker/decision_reviewer.py`. The runtime itself has no test-until-green step.

## Try it

In the demo, the first "Fixed" message fails verification on purpose; the trace shows attempt 1 failed and attempt 2 passed.

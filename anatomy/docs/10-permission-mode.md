# 10. Permission mode

*Group: Checks and guardrails* · [back to the overview](../README.md)

## What it is

The rule set that decides, for every tool call, whether it runs (allow), waits for a person (ask), or is refused (deny).

## Why it matters

It is how a person stays in charge of what the agent does, without approving every read.

## How it goes wrong

- "Ask" with nobody there silently becoming "allow". Fail closed.
- Broad allow rules overriding a specific deny. A deny should always win.
- Approval prompts so frequent that people click yes without reading.

## In minharness

`permissions.py`: `Rule` matches a tool name glob plus an optional path or command pattern; `PermissionPolicy` lets any deny win, else the most specific rule; `default_policy` allows reads and `python -m pytest`, asks for writes and other commands, and denies `.env` and `.git`.

## In OpenWorker

`harness/runtime/src/permissions.rs` (`Mode::Ask`, `AutoApprove`, `Bypass`; `classify`, `hard_check`, `approval_decision`) and `coworker/permissions.py`.

## Try it

Run `minharness demo --live`: every write asks you first, and the `.env` read is refused without asking.

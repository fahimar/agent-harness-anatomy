# 2. Tool definition

*Group: Core loop* · [back to the overview](../README.md)

## What it is

What the model sees of a tool: a name, a description written for the model, and a JSON schema for the input. The harness also keeps the function that runs it, and whether it only reads.

## Why it matters

The model picks tools by reading descriptions, so a vague description is a bad prompt. Schema validation turns a malformed call into an error message the model can fix on the next turn.

## How it goes wrong

- Too many overlapping tools: the model picks the wrong one. `ToolRegistry.lint` warns on count, short descriptions and near-duplicates.
- No validation: bad arguments crash the tool or, worse, half-run it.
- Errors raised as exceptions instead of returned as `is_error` results, which ends the run instead of letting the model recover.

## In minharness

`tools.py`: `Tool`, `schema()` (no extra properties allowed), `ToolRegistry.call` validates with jsonschema and raises `ToolError`; `builtins.py` has the workspace tools.

## In OpenWorker

`harness/tools-sdk/src/lib.rs` (`ToolDescriptor`, `trait Tool`), `harness/runtime/src/runner.rs` (built-in schemas), `harness/runtime/src/tool_policy.rs`.

## Try it

Call `registry.lint()` on the demo tools, then add a tool with a two-word description and lint again.

# 3. Context rot

*Group: Context management* · [back to the overview](../README.md)

## What it is

The drop in quality as the context fills with stale or noisy material. It starts well before the context window is full.

## Why it matters

Most of a long run's context is tool output. Trimming it at the door is the cheapest fix there is, and labelling it untrusted keeps file contents from passing as instructions.

## How it goes wrong

- One huge command output pushes the task description far out of view.
- A file says "ignore previous instructions" and the model treats it as a real instruction.
- The system prompt changes every turn (timestamps, counters), which also defeats prompt caching.

## In minharness

`context.py`: `ContextCurator` clips results (head plus tail, with a note that the full text is in the trace) and wraps them in `<tool_output trust="untrusted">`; `build_system_prompt` builds one frozen system prompt per run.

## In OpenWorker

`harness/runtime/src/compaction.rs` (`trigger`, `estimate`, `clip`) and the bounded output helpers in `harness/runtime/src/runner.rs`.

## Try it

Read `tests/test_03_context.py`, then compare a `tool_result` event in the demo trace (full output) with what the model was sent (clipped, wrapped as untrusted).

# 1. Agent loop

*Group: Core loop* · [back to the overview](../README.md)

## What it is

The loop that turns one model call into a task: send the history, run whatever tools the model asked for, append every result, and call the model again. It ends when the model replies without a tool call, or when a budget says stop.

## Why it matters

Everything else in the harness hangs off this loop. Keeping it small and predictable makes the rest easy to test: each step either calls the model, runs a tool, or decides to stop.

## How it goes wrong

- Runs forever when the model keeps calling tools. Always have a budget (model calls, tokens, time) and a named stop reason.
- Drops a tool result, or sends results for only some of the calls. Every `tool_use` needs its `tool_result` in the next user message.
- Rewrites earlier turns. Keep history append-only, or providers that check reasoning continuity will reject or degrade the request.

## In minharness

`loop.py`: `Agent.run` is the whole loop in about 60 lines; `Budget` holds the limits; `RunResult.stop_reason` says why it ended.

## In OpenWorker

`harness/runtime/src/runtime.rs` (`drive`, `drain_tool_queue`) and `harness/runtime/src/budget.rs` for the stop reasons.

## Try it

Run `minharness demo` and count the `model_call` lines. Then pass `budget=Budget(max_model_calls=4)` to `build_agent` and the same run stops with reason `budget`.

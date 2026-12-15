# 4. Compaction

*Group: Context management* · [back to the overview](../README.md)

## What it is

Replacing older turns with a short summary once the history passes a size threshold, while keeping the most recent turns word for word.

## Why it matters

It lets one run outlast the context window without losing the task, decisions made, and files touched.

## How it goes wrong

- Cutting in the middle of a tool round, which leaves a `tool_use` without its result and makes the next request invalid.
- A summary that drops the original task or the current error, so the agent starts over.
- Deleting the old turns for good. Archive them in the trace so you can still debug.

## In minharness

`compaction.py`: `Compactor.boundary` only cuts at a real user prompt; `compact` summarizes the rest (heuristically offline, or with `model_summarizer`), strips old thinking blocks from the kept tail, and traces a `compaction` event with the archived messages.

## In OpenWorker

`harness/runtime/src/compaction.rs` (`boundary`, `quality`, `working_state`, `summary_instructions`), `coworker/compaction.py`, `docs/harness/guides/sessions.md`.

## Try it

The demo uses `trigger_tokens=1100` (`demo_compactor` in `demo.py`), so compaction fires once. Raise it to 5000 and it never fires.

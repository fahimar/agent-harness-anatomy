# 12. Trace

*Group: Observability* · [back to the overview](../README.md)

## What it is

An append-only record of a run: every model call with token counts, every tool call and result, permission decisions, compactions, verifications, and why the run stopped.

## Why it matters

You cannot fix what you cannot see. Traces are also where evals and cost reports come from.

## How it goes wrong

- Logging only the final answer.
- Logging secrets. Keep credentials out of tool output before it is traced.
- One trace per process instead of per run, so parallel runs get mixed up. Give each run an id and link children to parents.

## In minharness

`trace.py`: `Tracer` writes JSONL with a run id, sequence number and parent link; `summarize` counts calls, errors, denials and tokens.

## In OpenWorker

`harness/observability/src/writer.rs` (`Recorder`, `RecordingSink`), `harness/observability/src/evaluations.rs`, `harness/trace-viewer`, and `coworker/audit.py`.

## Try it

Run `minharness trace <path>` on the demo's trace and compare the token totals with what the demo printed.

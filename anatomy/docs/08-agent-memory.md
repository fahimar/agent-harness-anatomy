# 8. Agent memory

*Group: Beyond the window* · [back to the overview](../README.md)

## What it is

Notes that survive between runs: decisions, rules, facts, progress. Kept outside the context and loaded as a short snapshot.

## Why it matters

Without it every run relearns the same things. With it, the agent can pick up where it left off.

## How it goes wrong

- Stale memories stated as fact. Date every entry and say whether it was verified.
- Memory that only grows. Cap it and let new entries replace old ones with the same key.
- Writing whatever a web page or file said into memory, which turns one injection into a permanent one.

## In minharness

`memory.py`: `FileMemory` keeps a plain `MEMORY.md` with one dated line per key, a `verified` flag, a cap, and `memory_save`, `memory_search` and `memory_drop` tools.

## In OpenWorker

`harness/runtime/src/assistant_tools.rs` (memory search and read tools), `harness/runtime/src/memory_management.rs`, `coworker/memory/`.

## Try it

After the demo, open `.agent/MEMORY.md` in the workspace it printed. `FileMemory(path).snapshot()` is exactly what the next run's system prompt would include.

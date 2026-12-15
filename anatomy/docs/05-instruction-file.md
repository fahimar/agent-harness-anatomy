# 5. Instruction file

*Group: Loaded knowledge* · [back to the overview](../README.md)

## What it is

A file kept in the project (`AGENTS.md`, `CLAUDE.md`) with the facts an agent needs every time: how to build and test, conventions, what not to touch.

## Why it matters

It is the cheapest way to make an agent behave like a teammate who has read the README, and it is versioned with the code.

## How it goes wrong

- It grows into a wiki and eats the context on every run. Keep it short; move task-specific know-how into skills.
- It says one thing and the code does another. Treat it as code and review changes to it.
- Untrusted repos can ship hostile instruction files. Load them only from workspaces you chose.

## In minharness

`instructions.py`: `load_instructions` reads an optional global file, then `AGENTS.md` and `CLAUDE.md`, labels each block with where it came from, and clips anything over the limit with a warning.

## In OpenWorker

`coworker/project.py` (global and project-root AGENTS.md ingestion) and `instruction_addendum` in `harness/runtime/src/runtime.rs`.

## Try it

Edit `src/minharness/demo_workspace/AGENTS.md` and rerun `minharness demo`; the header line says whether an instruction file was loaded, and `load_instructions(path).text` shows exactly what the model gets.

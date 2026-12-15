# 7. Subagent

*Group: Beyond the window* · [back to the overview](../README.md)

## What it is

A child agent started by a tool call, with a fresh context, its own budget, and a smaller tool set. It returns one short answer to the parent.

## Why it matters

Exploration is noisy. Doing it in a child keeps the parent's context for the actual work, and lets you give the child cheaper models and read-only tools.

## How it goes wrong

- The child returns its whole transcript, which defeats the point. Cap the answer.
- The child inherits write or shell access it does not need.
- Children starting children without limit. Give each a budget, and do not give the delegate tool to children.

## In minharness

`subagent.py`: `delegate_tool` builds a child `Agent` with only read-only tools, a child tracer linked to the parent run, and a clipped answer.

## In OpenWorker

`harness/runtime/src/agent_team.rs` and `docs/harness/guides/subagents.md` (each child has its own conversation and a restricted tool catalog).

## Try it

In the demo trace, find the events with a `parent_run_id`: that is the subagent's whole run.

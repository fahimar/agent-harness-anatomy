# 11. Sandbox

*Group: Checks and guardrails* · [back to the overview](../README.md)

## What it is

The environment where tool calls actually run, and the limits on what they can reach: files, network, processes, time.

## Why it matters

Permissions can be wrong. The sandbox limits the damage when they are.

## How it goes wrong

- Path tricks such as `../` or symlinks that escape the workspace.
- Commands run through a shell, so arguments become code.
- Secrets inherited from the parent environment.

## In minharness

`sandbox.py`: `LocalSandbox` keeps paths inside the root, runs only allowed programs without a shell, scrubs the environment and enforces a timeout. It is a guardrail, not isolation. `DockerSandbox` builds a locked-down `docker run` (no network, no capabilities, memory and process limits).

## In OpenWorker

`harness/runtime/src/sandbox.rs` (NVIDIA OpenShell policies and mounts), `direct_macos.rs`, `direct_windows.rs`, and `docs/openshell.md`, `docs/macos-sandbox.md`, `docs/windows-sandbox.md`.

## Try it

Look at `tests/test_11_sandbox.py` for the escape attempts it blocks.

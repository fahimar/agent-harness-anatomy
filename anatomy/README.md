# Agent harness anatomy

The model writes text. The **harness** is everything around it that turns that text into
work: the loop that keeps calling the model, the tools it may call, what goes into its
context, what it is allowed to touch, and how you find out afterwards what happened.

This folder takes 12 common harness terms, explains each one in plain words, and maps it
to two pieces of code:

- **`minharness`**: a small Python package in this folder, one module per term, small
  enough to read in an evening. It runs offline with a scripted model, or live against
  Claude.
- **OpenWorker's Rust harness**: the production harness that the rest of this repository
  contains (`harness/`, `coworker/`). Each term below points to where it lives there.

> বাংলা সংক্ষেপে: মডেল শুধু টেক্সট লেখে। সেই টেক্সটকে কাজে রূপ দেয় harness: লুপ, টুল,
> কনটেক্সট, পারমিশন, স্যান্ডবক্স আর ট্রেস। এখানে ১২টি টার্ম নিজের ভাষায় ব্যাখ্যা করা হয়েছে,
> প্রতিটির জন্য একটি ছোট Python মডিউল আছে, আর OpenWorker-এর আসল কোডে কোথায় আছে তাও দেখানো হয়েছে।

## The picture

```mermaid
flowchart LR
    subgraph Loaded["Loaded knowledge"]
        I5["5 Instruction file<br/>AGENTS.md"]
        S6["6 Skills<br/>index first, body on demand"]
    end

    subgraph Context["Context management"]
        R3["3 Context rot guard<br/>clip + mark untrusted"]
        C4["4 Compaction<br/>summarize old turns"]
    end

    subgraph Core["Core loop"]
        L1(("1 Agent loop"))
        M["Model"]
        T2["2 Tool definitions"]
    end

    subgraph Guard["Checks and guardrails"]
        P10["10 Permission mode<br/>allow / ask / deny"]
        X11["11 Sandbox"]
        V9["9 Verification loop<br/>run the tests"]
    end

    subgraph Beyond["Beyond the window"]
        A7["7 Subagent<br/>fresh context"]
        G8["8 Agent memory<br/>MEMORY.md"]
    end

    O12[["12 Trace (JSONL)"]]

    I5 --> L1
    S6 --> L1
    G8 --> L1
    L1 -- "system + history" --> M
    M -- "tool_use" --> L1
    L1 --> T2
    T2 --> P10 --> X11
    X11 -- "result" --> R3 --> L1
    C4 -. "when history grows" .-> L1
    T2 --> A7
    A7 -- "short answer only" --> L1
    L1 -- "says done" --> V9
    V9 -- "failed: feedback" --> L1
    L1 -. "every step" .-> O12
```

Read it left to right: knowledge is loaded once into the system prompt, the loop calls the
model, every tool call passes the permission check and the sandbox, results are trimmed
before they re-enter the context, and the run only counts as finished when the verifier
agrees. The trace records all of it.

## The 12 terms

### Core loop

**1. Agent loop.** Call the model, run the tools it asked for, append the results, call it
again, and stop when it answers without asking for a tool (or a budget runs out). The loop
is simple on purpose; the intelligence is in the model and the guardrails around it.

**2. Tool definition.** A name, a description the model reads, and a JSON schema for the
arguments. The description is a prompt, so write it for the model. Validate every call
against the schema and return a readable error instead of crashing, so the model can
correct itself.

### Context management

**3. Context rot.** Models get worse at using their context as it fills up, long before
the hard limit. The guard is cheap: keep the system prompt stable, clip big tool outputs
(keep the head and tail, put the full output in the trace), and label tool output as
untrusted data so text inside a file can't pose as an instruction.

**4. Compaction.** When history crosses a threshold, summarize the older turns into a
short note and keep the recent turns verbatim. Never cut inside a tool round (a
`tool_use` without its `tool_result` is an invalid request), and archive what you removed.

### Loaded knowledge

**5. Instruction file.** A file in the repo (`AGENTS.md`, `CLAUDE.md`) that tells the
agent how this project works: how to run tests, what not to touch. It is loaded on every
run, so keep it short and factual.

**6. Skills.** Packaged know-how for one kind of task. The model sees only a one-line
index of names and descriptions; it loads a skill's full text when it decides it needs it.
That keeps the context small while making a lot of knowledge reachable.

### Beyond the window

**7. Subagent.** A child agent with its own fresh context and fewer tools. It explores,
reads, or researches, and hands back only a short answer, so the parent's context stays
clean. Children get read-only tools by default.

**8. Agent memory.** Notes that outlive one run: decisions, rules, facts. Stored outside
the context (here a plain `MEMORY.md`), loaded as a snapshot, and dated, because a memory
is only as true as the day it was written. Treat it as a hint to verify, not as truth.

### Checks and guardrails

**9. Verification loop.** "Done" is a claim, so check it. When the model says it has
finished, run an objective check (the test suite); if it fails, feed the failure back and
let the loop continue, up to a fixed number of attempts.

**10. Permission mode.** Every tool call is classified as allow, ask (a person approves),
or deny. A deny rule always wins; otherwise the most specific rule decides. With nobody
there to ask, "ask" fails closed.

**11. Sandbox.** Where commands actually run, and what they can reach. Permissions decide
*whether* a call runs; the sandbox limits *what it can do* if something slips through:
paths stay inside the workspace, no shell, scrubbed environment, timeouts. For real
isolation, use a container or OS sandbox.

### Observability

**12. Trace.** An append-only log of every model call, tool call, permission decision,
compaction and verification, with token counts. It is how you debug a run, measure cost,
and build evals later.

## Where each term lives

| # | Term | `minharness` | OpenWorker (this repo) |
|---|------|--------------|------------------------|
| 1 | Agent loop | `loop.py` (`Agent.run`, `Budget`) | `harness/runtime/src/runtime.rs` (`drive`, `drain_tool_queue`), `harness/runtime/src/budget.rs` |
| 2 | Tool definition | `tools.py` (`Tool`, `ToolRegistry.lint`) | `harness/tools-sdk/src/lib.rs` (`ToolDescriptor`, `trait Tool`), `harness/runtime/src/runner.rs`, `tool_policy.rs` |
| 3 | Context rot | `context.py` (`ContextCurator`) | `harness/runtime/src/compaction.rs` (`trigger`, `estimate`, `clip`), bounded output in `runner.rs` |
| 4 | Compaction | `compaction.py` (`Compactor`) | `harness/runtime/src/compaction.rs`, `coworker/compaction.py`, `docs/harness/guides/sessions.md` |
| 5 | Instruction file | `instructions.py` | `coworker/project.py` (AGENTS.md ingestion), `instruction_addendum` in the runtime |
| 6 | Skills | `skills.py` (`SkillLibrary`) | `harness/runtime/src/skills.rs` (`catalog`, `load_skill`) |
| 7 | Subagent | `subagent.py` (`delegate_tool`) | `harness/runtime/src/agent_team.rs`, `docs/harness/guides/subagents.md` |
| 8 | Agent memory | `memory.py` (`FileMemory`) | `harness/runtime/src/assistant_tools.rs`, `memory_management.rs`, `coworker/memory/` |
| 9 | Verification loop | `verify.py` (`CommandVerifier`) | `agent_team.rs` (team verification), `coworker/reviewer.py`, `coworker/decision_reviewer.py` |
| 10 | Permission mode | `permissions.py` (`PermissionPolicy`) | `harness/runtime/src/permissions.rs` (`Mode::Ask/AutoApprove/Bypass`), `coworker/permissions.py` |
| 11 | Sandbox | `sandbox.py` (`LocalSandbox`, `DockerSandbox`) | `harness/runtime/src/sandbox.rs` (OpenShell), `direct_macos.rs`, `direct_windows.rs`, `docs/openshell.md` |
| 12 | Trace | `trace.py` (`Tracer`, `summarize`) | `harness/observability/src/writer.rs`, `harness/trace-viewer`, `coworker/audit.py` |

One honest difference: OpenWorker has no built-in "run the tests until green" step in its
runtime. Verification there shows up as verifier roles in agent teams and as reviewer
models; `minharness` uses a plain test-runner check because it is the easiest to see.

Each term has a one-page note in [`docs/`](docs/): what it is, why it matters, how it
fails, and where to look in both codebases.

## Quickstart

Python 3.10 or newer.

```bash
cd anatomy
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest                 # one test file per term
minharness demo        # offline run with a scripted model, no API key needed
```

The demo fixes a bug in a tiny `calc.py`. On the way it loads a skill, delegates to a
subagent, gets denied reading `.env`, claims success too early, fails verification, gets
compacted, reruns the tests, fixes the real bug, and saves a memory. Each line of the
output is labelled with the term it shows. Inspect the trace afterwards:

```bash
minharness trace /path/printed/by/the/demo/trace.jsonl
```

### Live run with Claude

```bash
pip install -e ".[anthropic]"
ant auth login          # or set ANTHROPIC_API_KEY
minharness demo --live  # asks you y/N before every file write
```

The live adapter (`models/anthropic_model.py`) uses `claude-opus-5-5` with adaptive
thinking and an `effort` setting, passes thinking blocks back unchanged, and keeps history
append-only. It also turns on the API's server-side refusal fallback by default
(`fallbacks="default"`); pass `refusal_fallback=False` to switch it off.

> বাংলায়: উপরের কমান্ডগুলো চালালে API key ছাড়াই অফলাইন ডেমো চলবে। Claude দিয়ে
> চালাতে চাইলে `ant auth login` করে `minharness demo --live` চালাও; প্রতিটা ফাইল লেখার
> আগে তোমার অনুমতি চাইবে।

## What the 12 terms leave out

A harness you would ship needs more than these twelve:

- **Evals.** A fixed set of tasks scored automatically, so you can tell whether a prompt or
  model change helped. Traces are the raw material.
- **Cost and token budgets.** Per run and per user, with a clear stop reason.
  (`minharness` has a basic `Budget`.)
- **Prompt-injection defense.** Labelling tool output as untrusted is a start; real
  defense also limits what a run that read untrusted data may do next.
- **Human in the loop beyond yes/no.** Editing a proposed action, pausing and resuming,
  escalation.
- **Retries and idempotency.** Network errors, rate limits, and tools that must not run
  twice (sending mail, payments).
- **Prompt caching.** A stable prefix (tools, system prompt) makes long loops much cheaper.
- **Model routing and fallback.** Cheaper models for subagents, a fallback when a model
  declines or is down.
- **Checkpoint and resume.** Surviving a crash in the middle of a long run.
- **Secrets handling.** Keeping credentials out of the context, the trace, and the sandbox.
- **Rate limits and concurrency.** Many runs and parallel tool calls at once.

## Credits

The list of 12 terms and their grouping come from a post by **Shivani Virdi**
([neosage.io](https://neosage.io)), which cites:

- OpenAI, *Unrolling the Codex agent loop* (January 2026)
- Anthropic, *Effective context engineering for AI agents*

The explanations, diagram and code here are written from scratch for this repository.
OpenWorker is © Andrew Ng and contributors, MIT licensed (see the root `LICENSE`);
`minharness` is under the same MIT license.

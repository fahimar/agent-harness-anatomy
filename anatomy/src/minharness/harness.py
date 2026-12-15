"""Wire the 12 parts into one agent for a workspace folder."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from .builtins import workspace_tools
from .compaction import Compactor
from .context import ContextCurator, build_system_prompt
from .instructions import load_instructions
from .loop import Agent, Budget
from .memory import FileMemory
from .models.base import Model
from .permissions import Approver, PermissionPolicy, default_policy
from .sandbox import LocalSandbox
from .skills import SkillLibrary
from .subagent import delegate_tool
from .tools import ToolRegistry
from .trace import Tracer
from .verify import CommandVerifier


@dataclass
class HarnessParts:
    agent: Agent
    sandbox: LocalSandbox
    memory: FileMemory
    skills: SkillLibrary
    tracer: Tracer
    warnings: list[str]


def build_agent(
    workspace: str | Path,
    model: Model,
    *,
    child_model_factory: Optional[Callable[[], Model]] = None,
    approver: Optional[Approver] = None,
    permissions: Optional[PermissionPolicy] = None,
    trace_path: Optional[str | Path] = None,
    compactor: Optional[Compactor] = None,
    verify: bool = True,
    budget: Optional[Budget] = None,
) -> HarnessParts:
    workspace = Path(workspace).resolve()
    sandbox = LocalSandbox(workspace)                                    # 11 sandbox
    tracer = Tracer(path=trace_path)                                     # 12 trace
    policy = permissions or default_policy(approver)                    # 10 permission mode
    instructions = load_instructions(workspace)                          # 5 instruction file
    skills = SkillLibrary(workspace / "skills")                          # 6 skills
    memory = FileMemory(workspace / ".agent" / "MEMORY.md")              # 8 agent memory

    tools = ToolRegistry().add(*workspace_tools(sandbox), skills.tool(), *memory.tools())  # 2 tool definitions
    if child_model_factory is not None:                                  # 7 subagent
        tools.add(delegate_tool(model_factory=child_model_factory, tools=tools, permissions=policy, tracer=tracer))

    system = build_system_prompt(                                        # 3 context curation
        instructions=instructions.text,
        skills_index=skills.index(),
        memory_snapshot=memory.snapshot(),
    )
    agent = Agent(                                                       # 1 agent loop
        model,
        tools,
        system=system,
        permissions=policy,
        tracer=tracer,
        curator=ContextCurator(),
        compactor=compactor or Compactor(),                              # 4 compaction
        verifier=CommandVerifier(sandbox) if verify else None,           # 9 verification loop
        budget=budget,
    )
    return HarnessParts(agent, sandbox, memory, skills, tracer, instructions.warnings + tools.lint())

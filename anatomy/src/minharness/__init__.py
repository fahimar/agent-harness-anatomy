"""minharness: the 12 parts of an agent harness, one small module each.

    1 loop.Agent              7 subagent.delegate_tool
    2 tools.Tool              8 memory.FileMemory
    3 context.ContextCurator  9 verify.CommandVerifier
    4 compaction.Compactor   10 permissions.PermissionPolicy
    5 instructions           11 sandbox.LocalSandbox
    6 skills.SkillLibrary    12 trace.Tracer
"""

from .compaction import Compactor
from .context import ContextCurator, build_system_prompt, estimate_tokens
from .harness import build_agent
from .instructions import load_instructions
from .loop import Agent, Budget, RunResult
from .memory import FileMemory
from .permissions import Mode, PermissionPolicy, Rule, default_policy
from .sandbox import DockerSandbox, LocalSandbox, SandboxError
from .skills import SkillLibrary
from .subagent import delegate_tool
from .tools import Tool, ToolError, ToolRegistry, schema
from .trace import Tracer, read_trace, summarize
from .verify import CommandVerifier, VerificationResult

__version__ = "0.1.0"

__all__ = [
    "Agent", "Budget", "RunResult", "Tool", "ToolError", "ToolRegistry", "schema",
    "ContextCurator", "build_system_prompt", "estimate_tokens", "Compactor", "load_instructions",
    "SkillLibrary", "delegate_tool", "FileMemory", "CommandVerifier", "VerificationResult",
    "Mode", "PermissionPolicy", "Rule", "default_policy", "LocalSandbox", "DockerSandbox",
    "SandboxError", "Tracer", "read_trace", "summarize", "build_agent",
]  # fmt: skip

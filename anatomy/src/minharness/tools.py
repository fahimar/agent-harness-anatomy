"""Term 2 - Tool definition.

A tool is what the model sees (name, description, JSON-schema input) plus the
function the harness runs. The model picks a tool from the definition alone,
so the registry also lints the set: few tools, distinct names, real
descriptions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable

import jsonschema

NAME_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


class ToolError(Exception):
    """A tool failed in a way the model should see and can recover from."""


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict[str, Any]
    fn: Callable[[dict[str, Any]], Any]
    # Read-only tools are the default set handed to subagents.
    read_only: bool = False

    def definition(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


def schema(properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    """Small helper for strict object schemas."""
    return {
        "type": "object",
        "properties": properties,
        "required": required if required is not None else list(properties),
        "additionalProperties": False,
    }


@dataclass
class ToolRegistry:
    tools: dict[str, Tool] = field(default_factory=dict)

    def add(self, *tools: Tool) -> "ToolRegistry":
        for tool in tools:
            if tool.name in self.tools:
                raise ValueError(f"Duplicate tool name: {tool.name}")
            self.tools[tool.name] = tool
        return self

    def subset(self, names: list[str] | None = None, *, read_only: bool = False) -> "ToolRegistry":
        picked = [
            t
            for t in self.tools.values()
            if (names is None or t.name in names) and (not read_only or t.read_only)
        ]
        return ToolRegistry().add(*picked)

    def definitions(self) -> list[dict[str, Any]]:
        # Stable order keeps the request prefix identical between calls (cache friendly).
        return [self.tools[name].definition() for name in sorted(self.tools)]

    def call(self, name: str, tool_input: dict[str, Any]) -> Any:
        tool = self.tools.get(name)
        if tool is None:
            raise ToolError(f"Unknown tool '{name}'. Available: {', '.join(sorted(self.tools))}")
        try:
            jsonschema.validate(tool_input, tool.input_schema)
        except jsonschema.ValidationError as exc:
            raise ToolError(f"Invalid input for {name}: {exc.message}") from exc
        return tool.fn(tool_input)

    def lint(self, max_tools: int = 20) -> list[str]:
        """Warnings about a tool set that will confuse the model."""
        warnings: list[str] = []
        if len(self.tools) > max_tools:
            warnings.append(f"{len(self.tools)} tools; models choose better from fewer than {max_tools}.")
        seen: dict[str, str] = {}
        for tool in self.tools.values():
            if not NAME_RE.match(tool.name):
                warnings.append(f"{tool.name}: name must match {NAME_RE.pattern}.")
            if len(tool.description.split()) < 5:
                warnings.append(f"{tool.name}: description is too short to choose by.")
            key = " ".join(sorted(set(tool.description.lower().split())))
            if key in seen:
                warnings.append(f"{tool.name}: description duplicates {seen[key]}.")
            seen[key] = tool.name
            if tool.input_schema.get("type") != "object":
                warnings.append(f"{tool.name}: input_schema must be an object schema.")
        return warnings

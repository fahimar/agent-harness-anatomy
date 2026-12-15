"""Term 6 - Skills.

A skill is a folder with a SKILL.md (front matter ``name`` and ``description``,
then the instructions) and optional scripts. Only the one-line index sits in
the system prompt; the body enters the conversation when the model calls
``load_skill``. That is progressive disclosure: many skills, little context.
Skill text is guidance, never a permission grant.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .tools import Tool, ToolError, schema


@dataclass
class Skill:
    name: str
    description: str
    body: str
    folder: Path


def parse_skill(path: Path) -> Skill:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise ValueError(f"{path}: SKILL.md must start with front matter")
    _, header, body = text.split("---", 2)
    meta: dict[str, str] = {}
    for line in header.strip().splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    if not meta.get("name") or not meta.get("description"):
        raise ValueError(f"{path}: front matter needs name and description")
    return Skill(meta["name"], meta["description"], body.strip(), path.parent)


class SkillLibrary:
    def __init__(self, root: str | Path | None) -> None:
        self.skills: dict[str, Skill] = {}
        self.loaded: list[str] = []
        if root is not None and Path(root).is_dir():
            for path in sorted(Path(root).glob("*/SKILL.md")):
                skill = parse_skill(path)
                self.skills[skill.name] = skill

    def index(self) -> str:
        return "\n".join(f"- {s.name}: {s.description}" for s in self.skills.values())

    def load(self, name: str) -> str:
        skill = self.skills.get(name)
        if skill is None:
            raise ToolError(f"No skill named '{name}'. Available: {', '.join(self.skills) or 'none'}")
        if name not in self.loaded:
            self.loaded.append(name)
        files = sorted(p.name for p in skill.folder.iterdir() if p.name != "SKILL.md")
        extra = f"\n\nFiles in this skill: {', '.join(files)}" if files else ""
        return f"# Skill: {skill.name}\n\n{skill.body}{extra}"

    def tool(self) -> Tool:
        return Tool(
            name="load_skill",
            description="Load the full instructions of a skill listed in the system prompt, by name.",
            input_schema=schema({"name": {"type": "string", "description": "Skill name from the index"}}),
            fn=lambda args: self.load(args["name"]),
            read_only=True,
        )

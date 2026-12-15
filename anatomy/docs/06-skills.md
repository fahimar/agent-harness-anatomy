# 6. Skills

*Group: Loaded knowledge* · [back to the overview](../README.md)

## What it is

A folder with a `SKILL.md` (name, description, instructions) and optional resources. The model sees only the index; it calls `load_skill` to read the body when the task needs it.

## Why it matters

It is progressive disclosure: many skills cost a line each until one is used.

## How it goes wrong

- Descriptions too vague to trigger, so the skill never loads.
- Treating a skill as a permission grant. A skill is instructions; what the agent may do is still decided by permissions.
- Loading every skill up front, which brings context rot back.

## In minharness

`skills.py`: `parse_skill` reads the front matter, `SkillLibrary.index` lists names and descriptions, `load` returns the body and file list and records what was loaded.

## In OpenWorker

`harness/runtime/src/skills.rs` (`discover`, `catalog`, `load_skill`, `read_skill_resource`), which states that installed skills are instructions, never permission grants.

## Try it

Add a second folder under `src/minharness/demo_workspace/skills/` and print `SkillLibrary(path).index()`: only its one-line description shows until it is loaded.

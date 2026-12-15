"""Term 6: skills."""

import pytest

from minharness import SkillLibrary, ToolError


@pytest.fixture
def library(tmp_path):
    d = tmp_path / "skills" / "release"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("---\nname: release\ndescription: How to cut a release.\n---\nSTEP ONE: tag it.\n")
    (d / "bump.py").write_text("print('bump')\n")
    return SkillLibrary(tmp_path / "skills")


def test_only_names_and_descriptions_are_indexed(library):
    assert library.index() == "- release: How to cut a release."
    assert "STEP ONE" not in library.index()


def test_body_loads_on_demand(library):
    body = library.tool().fn({"name": "release"})
    assert "STEP ONE" in body and "bump.py" in body
    assert library.loaded == ["release"]


def test_unknown_skill(library):
    with pytest.raises(ToolError):
        library.load("deploy")


def test_bad_front_matter(tmp_path):
    d = tmp_path / "skills" / "x"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("no header")
    with pytest.raises(ValueError):
        SkillLibrary(tmp_path / "skills")

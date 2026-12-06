"""Skills library integration: push/pull against the real API seam."""

import pytest

from basic_memory.cli.commands.skills import (
    fetch_project_skills,
    materialize_skills,
    push_skill,
)
from basic_memory.skills_library import SkillNoteError, is_managed_skill_file

pytestmark = pytest.mark.asyncio

SKILL_V1 = """\
---
name: deploy-checklist
description: "Deploy checklist. Use before shipping to production."
---

# Deploy Checklist

- run the smoke suite
"""

SKILL_V2 = SKILL_V1.replace("run the smoke suite", "run the smoke suite\n- tag the release")


async def test_push_then_fetch_roundtrip(client, test_project):
    name = await push_skill(client, test_project.external_id, SKILL_V1)
    assert name == "deploy-checklist"

    skills = await fetch_project_skills(client, test_project.external_id)
    assert "deploy-checklist" in skills
    assert "run the smoke suite" in skills["deploy-checklist"].content


async def test_push_updates_existing_note(client, test_project):
    await push_skill(client, test_project.external_id, SKILL_V1)
    await push_skill(client, test_project.external_id, SKILL_V2)

    skills = await fetch_project_skills(client, test_project.external_id)
    assert "tag the release" in skills["deploy-checklist"].content


async def test_push_rejects_malformed_skill(client, test_project):
    with pytest.raises(SkillNoteError):
        await push_skill(client, test_project.external_id, "# no frontmatter\n")


async def test_materialize_lifecycle(client, test_project, tmp_path):
    await push_skill(client, test_project.external_id, SKILL_V1)
    skills = await fetch_project_skills(client, test_project.external_id)
    target = tmp_path / "host-skills"

    first = materialize_skills(skills, target)
    assert first == {"deploy-checklist": "installed"}
    installed_file = target / "deploy-checklist" / "SKILL.md"
    assert is_managed_skill_file(installed_file.read_text())

    second = materialize_skills(skills, target)
    assert second == {"deploy-checklist": "unchanged"}

    await push_skill(client, test_project.external_id, SKILL_V2)
    updated_skills = await fetch_project_skills(client, test_project.external_id)
    third = materialize_skills(updated_skills, target)
    assert third == {"deploy-checklist": "updated"}
    assert "tag the release" in installed_file.read_text()


async def test_materialize_never_overwrites_unmanaged(client, test_project, tmp_path):
    await push_skill(client, test_project.external_id, SKILL_V1)
    skills = await fetch_project_skills(client, test_project.external_id)

    target = tmp_path / "host-skills"
    manual = target / "deploy-checklist" / "SKILL.md"
    manual.parent.mkdir(parents=True)
    manual.write_text("my hand-written skill, not managed\n")

    outcomes = materialize_skills(skills, target)
    assert outcomes == {"deploy-checklist": "conflict"}
    assert manual.read_text() == "my hand-written skill, not managed\n"

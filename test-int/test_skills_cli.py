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


FOLDER_SKILL_MD = """\
---
name: folder-skill
description: "A skill with companions. Use for multi-file tests."
---

# Folder Skill
"""


async def test_push_folder_and_pull_tree(client, test_project, tmp_path, tmp_path_factory):
    from basic_memory.cli.commands.skills import (
        push_skill_folder,
        skill_trees,
        materialize_trees,
    )

    # Outside tmp_path: that IS the test project's directory, and the write
    # endpoint rightly refuses to shadow files that already exist on disk.
    root = tmp_path_factory.mktemp("skill-src") / "folder-skill"
    (root / "references").mkdir(parents=True)
    (root / "scripts").mkdir()
    (root / "SKILL.md").write_text(FOLDER_SKILL_MD)
    (root / "references" / "notes.md").write_text("# Notes\n")
    (root / "scripts" / "run.py").write_text("print('hi')\n")

    pushed = await push_skill_folder(client, test_project.external_id, root)
    assert pushed == "folder-skill"

    trees = await skill_trees(client, test_project.external_id)
    assert "SKILL.md" in trees["folder-skill"]

    target = tmp_path / "host"
    outcomes = materialize_trees(trees, target)
    assert outcomes["folder-skill"] == "installed"
    # Markdown companions are canonical notes: body survives, canonical
    # frontmatter keys may be added (same contract as SKILL.md).
    notes = (target / "folder-skill" / "references" / "notes.md").read_text()
    assert "# Notes" in notes
    # Non-markdown companions round-trip byte-identically.
    assert (target / "folder-skill" / "scripts" / "run.py").read_text() == "print('hi')\n"
    assert is_managed_skill_file((target / "folder-skill" / "SKILL.md").read_text())


async def test_drafts_excluded_from_pull_and_promoted(client, test_project):
    from basic_memory.cli.commands.skills import (
        draft_skill_names,
        promote_draft,
        push_skill,
        skill_trees,
    )

    draft = FOLDER_SKILL_MD.replace("folder-skill", "draft-skill").replace(
        "drafts/draft-skill", "x"
    )
    # Push a draft by writing into drafts/<name>/
    await push_skill(
        client,
        test_project.external_id,
        draft,
        directory_override="drafts/draft-skill",
    )

    assert await draft_skill_names(client, test_project.external_id) == ["draft-skill"]
    trees = await skill_trees(client, test_project.external_id)
    assert "draft-skill" not in trees  # drafts never materialize

    await promote_draft(client, test_project.external_id, "draft-skill")
    trees_after = await skill_trees(client, test_project.external_id)
    assert "draft-skill" in trees_after
    assert await draft_skill_names(client, test_project.external_id) == []


async def test_export_round_trips_pushed_folder(client, test_project, tmp_path_factory):
    """Task 33: push folder -> export produces the original portable tree."""
    from basic_memory.cli.commands.skills import push_skill_folder, skill_trees
    from basic_memory.skills_library import export_skill_tree

    root = tmp_path_factory.mktemp("export-src") / "roundtrip-skill"
    (root / "references").mkdir(parents=True)
    (root / "scripts").mkdir()
    skill_md = (
        "---\n"
        "name: roundtrip-skill\n"
        'description: "Round trip. Use for export tests."\n'
        "---\n\n# Roundtrip\n"
    )
    (root / "SKILL.md").write_text(skill_md)
    (root / "references" / "notes.md").write_text("# Notes\n\nsome reference\n")
    (root / "scripts" / "run.py").write_text("print('rt')\n")

    await push_skill_folder(client, test_project.external_id, root)
    trees = await skill_trees(client, test_project.external_id)
    exported = export_skill_tree(trees["roundtrip-skill"])

    # Frontmatter is compared semantically: the canonical write path
    # re-serializes YAML (e.g. drops redundant quotes) — same data, new bytes.
    import yaml

    def split(doc: str) -> tuple[dict, str]:
        head, body = doc.split("---\n", 2)[1:]
        return yaml.safe_load(head), body

    exported_fm, exported_body = split(exported["SKILL.md"])
    original_fm, original_body = split(skill_md)
    assert exported_fm == original_fm
    assert exported_body == original_body
    # Non-frontmatter payloads are byte-identical.
    assert exported["references/notes.md"] == "# Notes\n\nsome reference\n"
    assert exported["scripts/run.py"] == "print('rt')\n"

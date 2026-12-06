"""Tests for the skills-library core helpers."""

import pytest

from basic_memory.skills_library import (
    MANAGED_MARKER,
    SkillNoteError,
    host_skills_dir,
    is_managed_skill_file,
    parse_skill_note,
    render_managed_skill_file,
    skill_note_directory,
)

VALID_SKILL = """\
---
name: my-skill
description: "Does a thing. Use when the thing is needed."
---

# My Skill

Body content.
"""


class TestParseSkillNote:
    def test_parses_name_and_description(self):
        skill = parse_skill_note(VALID_SKILL)
        assert skill.name == "my-skill"
        assert "Does a thing" in skill.description

    def test_missing_frontmatter_fails_loudly(self):
        with pytest.raises(SkillNoteError, match="frontmatter"):
            parse_skill_note("# Just markdown\n")

    def test_missing_name_fails_loudly(self):
        with pytest.raises(SkillNoteError, match="name"):
            parse_skill_note('---\ndescription: "d"\n---\nbody\n')

    def test_missing_description_fails_loudly(self):
        with pytest.raises(SkillNoteError, match="description"):
            parse_skill_note("---\nname: x\n---\nbody\n")

    def test_invalid_name_rejected(self):
        with pytest.raises(SkillNoteError, match="name"):
            parse_skill_note('---\nname: "Bad Name!"\ndescription: "d"\n---\nbody\n')


class TestManagedFiles:
    def test_marker_survives_round_trip(self):
        rendered = render_managed_skill_file(VALID_SKILL)
        assert is_managed_skill_file(rendered)
        # Frontmatter stays first — hosts parse SKILL.md frontmatter at the
        # start of the file, so the marker must not precede it.
        assert rendered.startswith("---")

    def test_unmanaged_file_not_detected(self):
        assert not is_managed_skill_file(VALID_SKILL)


class TestPaths:
    def test_skill_note_directory(self):
        assert skill_note_directory("my-skill") == "my-skill"

    def test_host_skills_dirs(self, monkeypatch, tmp_path):
        monkeypatch.setenv("HOME", str(tmp_path))
        assert host_skills_dir("claude-code") == tmp_path / ".claude" / "skills"
        assert host_skills_dir("kimi-code") == tmp_path / ".kimi-code" / "skills"
        assert host_skills_dir("codex") == tmp_path / ".codex" / "skills"
        with pytest.raises(SkillNoteError):
            host_skills_dir("unknown")

    def test_marker_is_stable(self):
        assert MANAGED_MARKER in render_managed_skill_file(VALID_SKILL)


class TestCollectSkillFiles:
    def test_collects_folder_with_companions(self, tmp_path):
        from basic_memory.skills_library import collect_skill_files

        root = tmp_path / "my-skill"
        (root / "references").mkdir(parents=True)
        (root / "scripts").mkdir()
        (root / "SKILL.md").write_text(VALID_SKILL)
        (root / "references" / "checklist.md").write_text("# Checklist\n")
        (root / "scripts" / "run.py").write_text("print('hi')\n")

        files = collect_skill_files(root)
        assert set(files) == {"SKILL.md", "references/checklist.md", "scripts/run.py"}
        assert files["scripts/run.py"] == "print('hi')\n"

    def test_missing_skill_md_fails(self, tmp_path):
        from basic_memory.skills_library import collect_skill_files

        root = tmp_path / "not-a-skill"
        root.mkdir()
        (root / "readme.md").write_text("hi")
        with pytest.raises(SkillNoteError, match="SKILL.md"):
            collect_skill_files(root)

    def test_binary_file_rejected(self, tmp_path):
        from basic_memory.skills_library import collect_skill_files

        root = tmp_path / "my-skill"
        root.mkdir()
        (root / "SKILL.md").write_text(VALID_SKILL)
        (root / "logo.png").write_bytes(b"\x89PNG\x00\xff")
        with pytest.raises(SkillNoteError, match="binary"):
            collect_skill_files(root)

    def test_content_type_mapping(self):
        from basic_memory.skills_library import content_type_for

        assert content_type_for("SKILL.md") == "text/markdown"
        assert content_type_for("references/a.markdown") == "text/markdown"
        assert content_type_for("scripts/run.py") == "text/plain"


class TestExport:
    def test_strips_canonical_keys_keeps_user_keys(self):
        from basic_memory.skills_library import strip_canonical_frontmatter

        stored = (
            "---\ntitle: my-skill\ntype: note\npermalink: skills/my-skill/skill\n"
            "name: my-skill\ndescription: d\nauthor: me\n---\n\n# Body\n"
        )
        exported = strip_canonical_frontmatter(stored)
        assert "title:" not in exported
        assert "permalink:" not in exported
        assert "type: note" not in exported
        assert "name: my-skill" in exported
        assert "author: me" in exported
        assert exported.endswith("# Body\n")

    def test_export_tree_unwraps_companions(self):
        from basic_memory.skills_library import export_skill_tree

        files = {
            "SKILL.md": "---\ntitle: x\ntype: note\nname: x\ndescription: d\n---\nbody\n",
            "scripts/run.py.md": "---\ntitle: t\nx-companion-path: scripts/run.py\n---\nprint('hi')\n",
        }
        exported = export_skill_tree(files)
        assert set(exported) == {"SKILL.md", "scripts/run.py"}
        assert exported["scripts/run.py"] == "print('hi')\n"
        assert "title:" not in exported["SKILL.md"]

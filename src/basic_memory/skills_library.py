"""Skills library core: skills as notes in a dedicated Basic Memory project.

A skill is a note at ``<skill-name>/SKILL.md`` inside the skills project
(default project name ``skills``). The note's frontmatter carries the skill's
``name``/``description`` (the SKILL.md format hosts already parse); the note
body is the skill content. ``bm skills push/pull/list`` move skills between
the project and agent host directories — sync across machines is the normal
memory sync, not a new mechanism.

Self-learning (drafting skills from memory) is a future module; this module
only moves skill files, it never generates them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

# Appended at the END of materialized files: SKILL.md frontmatter must stay
# the first thing in the file for hosts to parse it.
MANAGED_MARKER = "<!-- managed-by: basic-memory skills pull; edits will be overwritten -->"

DEFAULT_SKILLS_PROJECT = "skills"

_SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")

HOST_SKILLS_DIRS = {
    "claude-code": (".claude", "skills"),
    "codex": (".codex", "skills"),
    "kimi-code": (".kimi-code", "skills"),
}


class SkillNoteError(ValueError):
    """A skill note or file does not satisfy the SKILL.md contract."""


@dataclass(frozen=True, slots=True)
class SkillNote:
    name: str
    description: str
    content: str


def parse_skill_note(content: str) -> SkillNote:
    """Validate a SKILL.md document and extract its identity.

    Fails loudly (SkillNoteError) rather than materializing a skill no host
    would load.
    """
    if not content.startswith("---"):
        raise SkillNoteError("skill is missing YAML frontmatter (--- ... ---)")
    end = content.find("\n---", 3)
    if end == -1:
        raise SkillNoteError("skill frontmatter is not closed (missing ---)")
    try:
        frontmatter = yaml.safe_load(content[3:end])
    except yaml.YAMLError as error:
        raise SkillNoteError(f"skill frontmatter is not valid YAML: {error}") from error
    if not isinstance(frontmatter, dict):
        raise SkillNoteError("skill frontmatter must be a YAML mapping")

    name = frontmatter.get("name")
    description = frontmatter.get("description")
    if not isinstance(name, str) or not name.strip():
        raise SkillNoteError("skill frontmatter is missing 'name'")
    if not _SKILL_NAME_RE.match(name.strip()):
        raise SkillNoteError(f"skill name '{name}' must be lowercase letters, digits, and dashes")
    if not isinstance(description, str) or not description.strip():
        raise SkillNoteError(f"skill '{name}' frontmatter is missing 'description'")
    return SkillNote(name=name.strip(), description=description.strip(), content=content)


def skill_note_directory(name: str) -> str:
    """Folder inside the skills project that holds one skill's SKILL.md."""
    return name


def render_managed_skill_file(content: str) -> str:
    """Mark a materialized skill file as owned by `bm skills pull`."""
    if not content.endswith("\n"):
        content += "\n"
    return content + "\n" + MANAGED_MARKER + "\n"


def is_managed_skill_file(text: str) -> bool:
    return MANAGED_MARKER in text


def host_skills_dir(agent: str) -> Path:
    """The host's skill directory — the same location `install remote` uses."""
    parts = HOST_SKILLS_DIRS.get(agent)
    if parts is None:
        raise SkillNoteError(
            f"unknown agent '{agent}'; supported: {', '.join(sorted(HOST_SKILLS_DIRS))}"
        )
    return Path.home().joinpath(*parts)


DRAFTS_DIR = "drafts"

_MARKDOWN_SUFFIXES = {".md", ".markdown"}


def content_type_for(relative_path: str) -> str:
    """MIME type for a skill file: markdown notes vs plain-text companions."""
    suffix = Path(relative_path).suffix.lower()
    return "text/markdown" if suffix in _MARKDOWN_SUFFIXES else "text/plain"


def collect_skill_files(root: Path) -> dict[str, str]:
    """Read a local skill folder into {relative_path: text_content}.

    The folder must contain SKILL.md (the skill contract). Skills are
    text-only in this version: a binary companion fails loudly instead of
    being silently dropped or corrupted.
    """
    if not (root / "SKILL.md").is_file():
        raise SkillNoteError(f"{root} has no SKILL.md — not a skill folder")
    files: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        try:
            files[relative] = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as error:
            raise SkillNoteError(
                f"skill file '{relative}' is binary; multi-file skills are text-only"
            ) from error
    parse_skill_note(files["SKILL.md"])
    return files


# Frontmatter keys the canonical write path adds; exports strip them so the
# exported tree matches what a registry or another host expects (name and
# description stay, user keys stay).
CANONICAL_FRONTMATTER_KEYS = ("title", "type", "permalink")


def strip_canonical_frontmatter(content: str) -> str:
    """Remove canonical-only frontmatter keys, preserving everything else.

    Line-based on purpose: re-rendering YAML would reformat user frontmatter.
    Only the first frontmatter block is touched, only exact top-level keys.
    """
    if not content.startswith("---\n"):
        return content
    end = content.find("\n---\n", 3)
    if end == -1:
        return content
    head = content[4:end]
    body = content[end + 5 :]
    kept = [
        line
        for line in head.split("\n")
        if line.strip()
        and not any(line.startswith(f"{key}:") for key in CANONICAL_FRONTMATTER_KEYS)
    ]
    if not kept:
        # Nothing user-authored remains: drop the empty block entirely so a
        # companion that never had frontmatter exports without one. The one
        # leading newline is the separator canonical preparation inserted
        # between the (now removed) block and the body.
        return body.removeprefix("\n")
    return "---\n" + "\n".join(kept) + "\n---\n" + body


def export_skill_tree(files: dict[str, str]) -> dict[str, str]:
    """Convert a stored skill tree to its portable export form.

    Companion-wrapped files return to their original path and bytes;
    markdown files lose canonical frontmatter keys; SKILL.md keeps
    name/description.
    """
    exported: dict[str, str] = {}
    for relative, content in files.items():
        companion = _unwrap_companion_export(content)
        if companion is not None:
            original_path, original_bytes = companion
            exported[original_path] = original_bytes
        else:
            exported[relative] = strip_canonical_frontmatter(content)
    return exported


def _unwrap_companion_export(content: str) -> tuple[str, str] | None:
    """Local copy of the CLI unwrap to keep this module dependency-light."""
    if not content.startswith("---\n"):
        return None
    parts = content.split("---\n", 2)
    if len(parts) != 3:
        return None
    for line in parts[1].splitlines():
        if line.startswith("x-companion-path:"):
            return line.split(":", 1)[1].strip(), parts[2]
    return None

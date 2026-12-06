"""`bm skills` — move skills between the skills project and agent hosts.

Skills live as notes (`<name>/SKILL.md`) in a dedicated project (default
"skills"); see spec/SPEC-skills-library.md. These commands only move and
compare skill files — sync across machines is the normal memory sync.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

import typer
from httpx import AsyncClient
from rich.console import Console

from basic_memory.cli.app import app
from basic_memory.mcp.async_client import get_client
from basic_memory.mcp.project_context import get_active_project
from basic_memory.skills_library import (
    DEFAULT_SKILLS_PROJECT,
    DRAFTS_DIR,
    HOST_SKILLS_DIRS,
    MANAGED_MARKER,
    SkillNote,
    SkillNoteError,
    collect_skill_files,
    export_skill_tree,
    host_skills_dir,
    is_managed_skill_file,
    parse_skill_note,
    render_managed_skill_file,
    skill_note_directory,
)

skills_app = typer.Typer(help="Skills library: skills as notes, one source of truth.")
app.add_typer(skills_app, name="skills")

console = Console()


async def fetch_project_skills(
    client: AsyncClient, project_external_id: str
) -> dict[str, SkillNote]:
    """Read every `<name>/SKILL.md` note in the skills project."""
    response = await client.get(
        f"/v2/projects/{project_external_id}/directory/list",
        params={"dir_name": "/", "depth": 2, "page_size": 200},
    )
    response.raise_for_status()
    nodes = response.json()["nodes"]

    skills: dict[str, SkillNote] = {}
    for node in nodes:
        file_path = node.get("file_path") or ""
        if node.get("type") != "file" or not file_path.endswith("SKILL.md"):
            continue
        content_response = await client.get(
            f"/v2/projects/{project_external_id}/resource/{node['external_id']}"
        )
        content_response.raise_for_status()
        skill = parse_skill_note(content_response.text)
        skills[skill.name] = skill
    return skills


async def _write_skill_file(
    client: AsyncClient,
    project_external_id: str,
    *,
    title: str,
    directory: str,
    file_name: str,
    content: str,
    as_note: bool,
) -> str:
    # Only SKILL.md is a real note. Companions ride as text/plain so the
    # canonical note preparation does not inject frontmatter into them —
    # a pulled skill folder must reproduce the pushed bytes exactly.
    response = await client.post(
        f"/v2/projects/{project_external_id}/knowledge/write",
        json={
            "note": {
                "title": title,
                "directory": directory,
                "file_name": file_name,
                "content": content,
                "content_type": "text/markdown" if as_note else "text/plain",
            },
            "overwrite": True,
        },
    )
    response.raise_for_status()
    return response.json().get("kind")


async def push_skill(
    client: AsyncClient,
    project_external_id: str,
    content: str,
    directory_override: str | None = None,
) -> str:
    """Adopt a local SKILL.md document into the skills project. Returns the name.

    directory_override targets a non-default folder (e.g. drafts/<name> for
    skill-forge candidates).
    """
    skill = parse_skill_note(content)
    directory = directory_override or skill_note_directory(skill.name)
    kind = await _write_skill_file(
        client,
        project_external_id,
        title=skill.name,
        directory=directory,
        file_name="SKILL.md",
        content=content,
        as_note=True,
    )
    if kind not in ("created", "updated"):
        raise SkillNoteError(f"push did not land: {kind}")
    return skill.name


# Non-markdown companions ride inside a markdown note: the canonical write
# endpoint only accepts notes, so the original path travels in frontmatter
# and the exact bytes in the body. Materialization unwraps them verbatim.
COMPANION_PATH_KEY = "x-companion-path"


def wrap_companion(relative: str, content: str) -> str:
    return f"---\n{COMPANION_PATH_KEY}: {relative}\n---\n{content}"


def unwrap_companion(note_content: str) -> tuple[str, str] | None:
    """Return (original_path, original_bytes) for a companion note, else None."""
    if not note_content.startswith("---\n"):
        return None
    parts = note_content.split("---\n", 2)
    if len(parts) != 3:
        return None
    for line in parts[1].splitlines():
        if line.startswith(f"{COMPANION_PATH_KEY}:"):
            return line.split(":", 1)[1].strip(), parts[2]
    return None


async def push_skill_folder(client: AsyncClient, project_external_id: str, root: Path) -> str:
    """Adopt a whole skill folder (SKILL.md + text companions). Returns the name.

    SKILL.md and .md companions are canonical notes (the write path may add
    title/type/permalink to their frontmatter, like any note). Other text
    files are wrapped as companion notes and round-trip byte-identically.
    """
    files = collect_skill_files(root)
    skill = parse_skill_note(files["SKILL.md"])
    for relative, content in files.items():
        is_note = relative == "SKILL.md" or relative.endswith((".md", ".markdown"))
        stored = content if is_note else wrap_companion(relative, content)
        file_name = Path(relative).name if is_note else f"{Path(relative).name}.md"
        parent = Path(relative).parent.as_posix()
        directory = skill.name if parent == "." else f"{skill.name}/{parent}"
        kind = await _write_skill_file(
            client,
            project_external_id,
            title=f"{skill.name}/{relative}" if relative != "SKILL.md" else skill.name,
            directory=directory,
            file_name=file_name,
            content=stored,
            as_note=True,
        )
        if kind not in ("created", "updated"):
            raise SkillNoteError(f"push of '{relative}' did not land: {kind}")
    return skill.name


async def _list_files_under(
    client: AsyncClient, project_external_id: str, dir_name: str
) -> dict[str, str]:
    """{file_path: external_id} for every file under a directory, recursively."""
    response = await client.get(
        f"/v2/projects/{project_external_id}/directory/list",
        params={"dir_name": dir_name, "depth": 10, "page_size": 200},
    )
    if response.status_code == 404:
        return {}
    response.raise_for_status()
    return {
        node["file_path"]: node["external_id"]
        for node in response.json()["nodes"]
        if node.get("type") == "file"
    }


async def _read_resource(client: AsyncClient, project_external_id: str, entity_id: str) -> str:
    response = await client.get(f"/v2/projects/{project_external_id}/resource/{entity_id}")
    response.raise_for_status()
    return response.text


async def skill_trees(client: AsyncClient, project_external_id: str) -> dict[str, dict[str, str]]:
    """Top-level skills as {name: {relative_path: content}}; drafts excluded."""
    response = await client.get(
        f"/v2/projects/{project_external_id}/directory/list",
        params={"dir_name": "/", "depth": 1, "page_size": 200},
    )
    response.raise_for_status()
    trees: dict[str, dict[str, str]] = {}
    for node in response.json()["nodes"]:
        if node.get("type") != "directory":
            continue
        name = node["name"]
        if name == DRAFTS_DIR:
            continue
        files = await _list_files_under(client, project_external_id, node["directory_path"])
        tree: dict[str, str] = {}
        for file_path, entity_id in files.items():
            relative = file_path[len(name) + 1 :] if file_path.startswith(name + "/") else file_path
            tree[relative] = await _read_resource(client, project_external_id, entity_id)
        if "SKILL.md" in tree:
            trees[name] = tree
    return trees


async def draft_skill_names(client: AsyncClient, project_external_id: str) -> list[str]:
    """Names of draft skills under drafts/ (skill-forge candidates)."""
    response = await client.get(
        f"/v2/projects/{project_external_id}/directory/list",
        params={"dir_name": f"/{DRAFTS_DIR}", "depth": 2, "page_size": 200},
    )
    # A missing drafts folder is the normal state before the first forge run;
    # the directory endpoint reports it as 404 or 422 depending on the path form.
    if response.status_code in (404, 422):
        return []
    response.raise_for_status()
    names = {
        node["file_path"].split("/")[1]
        for node in response.json()["nodes"]
        if node.get("type") == "file" and node.get("file_path", "").endswith("SKILL.md")
    }
    return sorted(names)


async def promote_draft(client: AsyncClient, project_external_id: str, name: str) -> None:
    """The human gate: move drafts/<name> to <name>, making it a real skill."""
    response = await client.post(
        f"/v2/projects/{project_external_id}/knowledge/move-directory",
        json={"source_directory": f"{DRAFTS_DIR}/{name}", "destination_directory": name},
    )
    response.raise_for_status()


def materialize_trees(trees: dict[str, dict[str, str]], target_dir: Path) -> dict[str, str]:
    """Write skill trees into a host directory. Returns name -> outcome.

    Managed-ness is decided by the SKILL.md marker; companion files in a
    managed skill folder are overwritten freely, an unmanaged folder is a
    conflict and stays untouched.
    """
    outcomes: dict[str, str] = {}
    for name, files in sorted(trees.items()):
        skill_dir = target_dir / name
        skill_md = skill_dir / "SKILL.md"
        if (
            skill_dir.exists()
            and skill_md.is_file()
            and not is_managed_skill_file(skill_md.read_text())
        ):
            outcomes[name] = "conflict"
            continue
        rendered: dict[str, str] = {}
        for rel, content in files.items():
            companion = unwrap_companion(content)
            if companion is not None:
                original_path, original_bytes = companion
                rendered[original_path] = original_bytes
            elif rel == "SKILL.md":
                rendered[rel] = render_managed_skill_file(content)
            else:
                rendered[rel] = content
        if skill_dir.exists() and all(
            (skill_dir / rel).is_file() and (skill_dir / rel).read_text() == content
            for rel, content in rendered.items()
        ):
            outcomes[name] = "unchanged"
            continue
        existed = skill_dir.exists()
        for rel, content in rendered.items():
            target = skill_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
        outcomes[name] = "updated" if existed else "installed"
    return outcomes


def materialize_skills(skills: dict[str, SkillNote], target_dir: Path) -> dict[str, str]:
    """Write skills into a host directory. Returns name -> outcome.

    Outcomes: installed, updated, unchanged, conflict (an unmanaged file with
    the same name is never overwritten).
    """
    outcomes: dict[str, str] = {}
    for name, skill in sorted(skills.items()):
        skill_dir = target_dir / name
        target = skill_dir / "SKILL.md"
        rendered = render_managed_skill_file(skill.content)
        if target.is_file():
            existing = target.read_text()
            if not is_managed_skill_file(existing):
                outcomes[name] = "conflict"
                continue
            if existing == rendered:
                outcomes[name] = "unchanged"
                continue
            target.write_text(rendered)
            outcomes[name] = "updated"
        else:
            skill_dir.mkdir(parents=True, exist_ok=True)
            target.write_text(rendered)
            outcomes[name] = "installed"
    return outcomes


def _strip_marker(text: str) -> str:
    return text.replace(f"\n{MANAGED_MARKER}", "").rstrip("\n") + "\n"


async def _with_project(project: Optional[str], action):
    project = project or DEFAULT_SKILLS_PROJECT
    async with get_client(project_name=project) as client:
        project_item = await get_active_project(client, project, None)
        return await action(client, project_item.external_id)


@skills_app.command("push")
def push(
    path: Path = typer.Argument(..., help="Path to a local SKILL.md file"),
    project: Optional[str] = typer.Option(None, help="Skills project name"),
) -> None:
    """Adopt a local skill into the skills project (create or update)."""
    content = path.read_text()

    async def action(client: AsyncClient, ext: str) -> str:
        return await push_skill(client, ext, content)

    try:
        name = asyncio.run(_with_project(project, action))
    except SkillNoteError as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1)
    typer.echo(f"Pushed skill '{name}' to the skills project.")


@skills_app.command("pull")
def pull(
    agent: str = typer.Option(..., help=f"Host: {', '.join(sorted(HOST_SKILLS_DIRS))}"),
    project: Optional[str] = typer.Option(None, help="Skills project name"),
    target: Optional[Path] = typer.Option(None, help="Override the host skills directory"),
) -> None:
    """Materialize project skills into an agent host's skill directory."""
    try:
        target_dir = target or host_skills_dir(agent)
    except SkillNoteError as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(2)

    async def action(client: AsyncClient, ext: str):
        skills = await fetch_project_skills(client, ext)
        return materialize_skills(skills, target_dir)

    outcomes = asyncio.run(_with_project(project, action))
    for name, outcome in outcomes.items():
        typer.echo(f"{name}: {outcome}")
    conflicts = [n for n, o in outcomes.items() if o == "conflict"]
    if conflicts:
        typer.echo("Conflicts (unmanaged files left untouched): " + ", ".join(conflicts), err=True)


@skills_app.command("export")
def export_skills_cmd(
    name: Optional[str] = typer.Argument(None, help="Skill to export (default: all)"),
    out: Path = typer.Option(Path("skills-export"), "--out", help="Output directory"),
    project: Optional[str] = typer.Option(None, help="Skills project name"),
) -> None:
    """Export project skills as a portable SKILL.md folder tree.

    The output is registry-compatible: canonical frontmatter keys and managed
    markers are stripped, companion files return to their original paths.
    """

    async def action(client: AsyncClient, ext: str):
        return await skill_trees(client, ext)

    trees = asyncio.run(_with_project(project, action))
    if name is not None:
        if name not in trees:
            typer.echo(f"Error: no skill named '{name}' in the project", err=True)
            raise typer.Exit(1)
        trees = {name: trees[name]}
    if not trees:
        typer.echo("No skills to export.")
        return

    for skill_name, files in sorted(trees.items()):
        for relative, content in export_skill_tree(files).items():
            target = out / skill_name / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
        typer.echo(f"exported {skill_name} -> {out / skill_name}")


@skills_app.command("import")
def import_skills_cmd(
    path: Path = typer.Argument(..., help="Skill folder, folder of skills, or .zip"),
    project: Optional[str] = typer.Option(None, help="Skills project name"),
) -> None:
    """Adopt external skills (registry layout) into the skills project."""
    import tempfile
    import zipfile

    source = path
    cleanup: tempfile.TemporaryDirectory[str] | None = None
    if source.is_file() and source.suffix == ".zip":
        cleanup = tempfile.TemporaryDirectory()
        with zipfile.ZipFile(source) as archive:
            archive.extractall(cleanup.name)
        source = Path(cleanup.name)

    if (source / "SKILL.md").is_file():
        skill_dirs = [source]
    else:
        skill_dirs = sorted(child for child in source.iterdir() if (child / "SKILL.md").is_file())
    if not skill_dirs:
        typer.echo(f"Error: no SKILL.md found under {path}", err=True)
        raise typer.Exit(1)

    async def action(client: AsyncClient, ext: str) -> list[str]:
        return [await push_skill_folder(client, ext, d) for d in skill_dirs]

    try:
        names = asyncio.run(_with_project(project, action))
    except SkillNoteError as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1)
    finally:
        if cleanup is not None:
            cleanup.cleanup()
    typer.echo(f"Imported: {', '.join(names)}")


@skills_app.command("promote")
def promote(
    name: str = typer.Argument(..., help="Draft skill name (from drafts/<name>)"),
    project: Optional[str] = typer.Option(None, help="Skills project name"),
) -> None:
    """The human gate of skill-forge: promote drafts/<name> to a real skill."""

    async def action(client: AsyncClient, ext: str) -> None:
        drafts = await draft_skill_names(client, ext)
        if name not in drafts:
            raise SkillNoteError(
                f"no draft named '{name}'"
                + (f" (drafts: {', '.join(drafts)})" if drafts else " (no drafts)")
            )
        await promote_draft(client, ext, name)

    try:
        asyncio.run(_with_project(project, action))
    except SkillNoteError as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1)
    typer.echo(f"Promoted '{name}'. Distribute it with: bm skills pull --agent <host>")


@skills_app.command("list")
def list_skills(
    project: Optional[str] = typer.Option(None, help="Skills project name"),
) -> None:
    """Show skills in the project vs installed per host, with drift."""

    async def action(client: AsyncClient, ext: str):
        return await fetch_project_skills(client, ext)

    async def drafts_action(client: AsyncClient, ext: str):
        return await draft_skill_names(client, ext)

    skills = asyncio.run(_with_project(project, action))
    drafts = asyncio.run(_with_project(project, drafts_action))
    if drafts:
        typer.echo(f"Drafts (awaiting promote): {', '.join(drafts)}")
    if not skills:
        typer.echo("No skills in the project yet. Push one: bm skills push <path>/SKILL.md")
        return

    installed: dict[str, dict[str, str]] = {}
    for agent in sorted(HOST_SKILLS_DIRS):
        skills_dir = host_skills_dir(agent)
        installed[agent] = {}
        for name in skills:
            target = skills_dir / name / "SKILL.md"
            if not target.is_file():
                installed[agent][name] = "-"
            elif not is_managed_skill_file(target.read_text()):
                installed[agent][name] = "unmanaged"
            elif _strip_marker(target.read_text()) == skills[name].content.rstrip("\n") + "\n":
                installed[agent][name] = "in sync"
            else:
                installed[agent][name] = "drift"

    header = f"{'skill':<28}" + "".join(f"{a:<14}" for a in sorted(HOST_SKILLS_DIRS))
    typer.echo(header)
    for name in sorted(skills):
        row = f"{name:<28}" + "".join(f"{installed[a][name]:<14}" for a in sorted(HOST_SKILLS_DIRS))
        typer.echo(row)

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
    HOST_SKILLS_DIRS,
    MANAGED_MARKER,
    SkillNote,
    SkillNoteError,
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


async def push_skill(client: AsyncClient, project_external_id: str, content: str) -> str:
    """Adopt a local SKILL.md document into the skills project. Returns the name."""
    skill = parse_skill_note(content)
    response = await client.post(
        f"/v2/projects/{project_external_id}/knowledge/write",
        json={
            "note": {
                "title": skill.name,
                "directory": skill_note_directory(skill.name),
                "file_name": "SKILL.md",
                "content": content,
            },
            "overwrite": True,
        },
    )
    response.raise_for_status()
    kind = response.json().get("kind")
    if kind not in ("created", "updated"):
        raise SkillNoteError(f"push did not land: {kind}")
    return skill.name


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


@skills_app.command("list")
def list_skills(
    project: Optional[str] = typer.Option(None, help="Skills project name"),
) -> None:
    """Show skills in the project vs installed per host, with drift."""

    async def action(client: AsyncClient, ext: str):
        return await fetch_project_skills(client, ext)

    skills = asyncio.run(_with_project(project, action))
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

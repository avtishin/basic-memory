"""Connect an agent host to a hosted Basic Memory instance (`install remote`).

Unlike the marketplace-delegating installers in ``install.py``, this command
wires an agent to a *remote* ``basic-memory serve`` endpoint: it writes the
host's MCP client config, installs the bundled ``memory-*`` skills into the
host's skill directory, and adds the memory protocol so the agent uses the
shared memory proactively.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import typer

from basic_memory.cli.commands.install import InstallError, install_app

PROTOCOL_START = "<!-- basic-memory:protocol:start -->"
PROTOCOL_END = "<!-- basic-memory:protocol:end -->"

# The proactive-use conventions, shared by the CLAUDE.md block and the Kimi
# protocol skill. Mirrors docs/connecting-agents.md.
PROTOCOL_BODY = """\
## Shared memory (Basic Memory MCP)

You have a persistent memory server ("basic-memory" MCP) shared across all
agents and machines. Use it by default, not only when asked:

- Before answering questions about the user's projects, decisions, or past
  work, search memory first (bm_search / bm_recent with an explicit project).
- Save anything worth keeping — decisions, plans, findings, preferences —
  with bm_write, then say in one line what you saved. Leave out secrets.
- Use the project matching the domain (list with bm_project_list; ask if
  unsure). Session summaries go to `sessions/`, decisions to `decisions/`,
  runbooks to `runbooks/`.
- At the end of a substantial work session, capture the outcome as one
  coherent note (rewrite it on re-capture, don't append).

You are also building a shared wiki, not a pile of notes. While you work:

- Link every new note into the graph: search for related notes first and
  reference them with [[wikilinks]]; add typed relations for structure
  (`- relates_to [[Note]]`, `- supersedes [[Note]]`, `- depends_on [[Note]]`).
  When a link is important, add the backlink to the related note with
  bm_edit so the graph connects both ways.
- Reuse existing tags instead of inventing near-duplicates: check what
  tags related notes use before tagging (`#deploy` and `#deployment` in one
  graph is a bug). Tags live in frontmatter; categories in observations
  (`- [decision] ...`, `- [fact] ...`, `- [constraint] ...`).
- Keep an index note per folder/domain (`index.md` or `<domain> MOC.md`)
  listing the key notes with one-line summaries; update it when you add a
  significant note so humans and agents can enter the graph from one place.
- Prefer updating an existing note over creating a near-duplicate (search
  first, then bm_edit with the checksum). When new information contradicts
  an old note, update it or mark the old one superseded — never leave two
  contradictory notes unlinked.
- Traverse with bm_context when you need the neighborhood of a note, and
  use the memory-curate skill for periodic cleanup (orphans, stale tags,
  missing links) when the user asks to tidy the knowledge base.
"""

PROTOCOL_SKILL_MD = f"""\
---
name: basic-memory-protocol
description: "How to use the shared Basic Memory MCP proactively: search memory before answering, save decisions and session outcomes, note conventions (observations, wikilinks, tags). Use at session start and whenever the user's projects, decisions, or past work come up."
---

{PROTOCOL_BODY}"""


def upsert_marked_block(text: str, body: str) -> str:
    """Insert or replace the protocol block delimited by the markers.

    Everything outside the markers is preserved, so re-running the installer
    never duplicates the block and never touches the user's own instructions.
    """
    block = f"{PROTOCOL_START}\n{body.rstrip()}\n{PROTOCOL_END}"
    start = text.find(PROTOCOL_START)
    end = text.find(PROTOCOL_END)
    if start != -1 and end != -1 and end > start:
        return text[:start] + block + text[end + len(PROTOCOL_END) :]
    if text and not text.endswith("\n"):
        text += "\n"
    if text:
        text += "\n"
    return text + block + "\n"


def kimi_mcp_entry(url: str, token: str | None) -> dict[str, object]:
    """The mcp.json entry for the hosted server.

    Without a literal token the entry references BASIC_MEMORY_AUTH_TOKEN via
    bearerTokenEnvVar, so the secret never lands in a config file.
    """
    entry: dict[str, object] = {"url": url}
    if token:
        entry["headers"] = {"Authorization": f"Bearer {token}"}
    else:
        entry["bearerTokenEnvVar"] = "BASIC_MEMORY_AUTH_TOKEN"
    return entry


def merge_kimi_mcp_config(
    config: dict[str, object], url: str, token: str | None
) -> dict[str, object]:
    """Merge the basic-memory entry into an existing mcp.json document."""
    merged = dict(config)
    raw_servers = merged.get("mcpServers")
    servers: dict[str, object] = (
        {str(k): v for k, v in raw_servers.items()} if isinstance(raw_servers, dict) else {}
    )
    servers["basic-memory"] = kimi_mcp_entry(url, token)
    merged["mcpServers"] = servers
    return merged


def _copy_skills(target_dir: Path) -> list[str]:
    """Copy the bundled memory-* skills plus the protocol skill into target_dir."""
    from basic_memory.mcp.resources.skills import distributed_skills_root

    installed: list[str] = []
    target_dir.mkdir(parents=True, exist_ok=True)
    for skill_dir in sorted(distributed_skills_root().iterdir()):
        if not skill_dir.is_dir() or not skill_dir.name.startswith("memory-"):
            continue
        shutil.copytree(skill_dir, target_dir / skill_dir.name, dirs_exist_ok=True)
        installed.append(skill_dir.name)

    protocol_dir = target_dir / "basic-memory-protocol"
    protocol_dir.mkdir(exist_ok=True)
    (protocol_dir / "SKILL.md").write_text(PROTOCOL_SKILL_MD)
    installed.append("basic-memory-protocol")
    return installed


def _install_kimi_code(url: str, token: str | None, *, dry_run: bool) -> None:
    home = Path.home() / ".kimi-code"
    config_path = home / "mcp.json"
    typer.echo(f"MCP config:  {config_path} (server 'basic-memory' -> {url})")
    typer.echo(f"Skills:      {home / 'skills'} (memory-* + basic-memory-protocol)")
    if not token:
        typer.echo("Token:       via BASIC_MEMORY_AUTH_TOKEN env var (bearerTokenEnvVar)")
    if dry_run:
        return

    existing: dict[str, object] = {}
    if config_path.is_file():
        try:
            existing = json.loads(config_path.read_text())
        except json.JSONDecodeError as error:
            raise InstallError(f"{config_path} is not valid JSON: {error}") from error
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(merge_kimi_mcp_config(existing, url, token), indent=2) + "\n")

    installed = _copy_skills(home / "skills")
    typer.echo(f"Installed skills: {', '.join(installed)}")
    if not token:
        typer.echo(
            "Set BASIC_MEMORY_AUTH_TOKEN in the environment Kimi Code runs in, "
            "then check the connection with /mcp."
        )


def _install_claude_code(url: str, token: str | None, *, dry_run: bool) -> None:
    if not token:
        raise InstallError(
            "claude-code installs the Authorization header via the claude CLI; "
            "pass --token <BASIC_MEMORY_AUTH_TOKEN value>"
        )
    claude_md = Path.home() / ".claude" / "CLAUDE.md"
    typer.echo(f"MCP server:  claude mcp add --transport http basic-memory {url} --header ...")
    typer.echo(f"Protocol:    {claude_md} (marked block)")
    typer.echo(f"Skills:      {Path.home() / '.claude' / 'skills'} (memory-*)")
    if dry_run:
        return

    import subprocess

    executable = shutil.which("claude")
    if executable is None:
        raise InstallError("claude CLI not found on PATH. Install Claude Code first.")
    subprocess.run(
        [
            executable,
            "mcp",
            "add",
            "--transport",
            "http",
            "basic-memory",
            url,
            "--header",
            f"Authorization: Bearer {token}",
        ],
        check=True,
    )

    claude_md.parent.mkdir(parents=True, exist_ok=True)
    current = claude_md.read_text() if claude_md.is_file() else ""
    claude_md.write_text(upsert_marked_block(current, PROTOCOL_BODY))

    installed = _copy_skills(Path.home() / ".claude" / "skills")
    typer.echo(f"Installed skills: {', '.join(installed)}")


@install_app.command("remote")
def install_remote(
    agent: str = typer.Option(
        ...,
        help="Agent host to configure: claude-code or kimi-code",
    ),
    url: str = typer.Option(..., help="Hosted instance URL, e.g. https://memory.example.com/mcp"),
    token: str | None = typer.Option(
        None,
        help="BASIC_MEMORY_AUTH_TOKEN value. Omit to reference the env var instead (kimi-code).",
    ),
    dry_run: bool = typer.Option(False, "--dry-run", help="Print the plan without writing"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the confirmation prompt"),
) -> None:
    """Connect an agent host to a hosted Basic Memory instance.

    Writes the host's MCP client config, installs the bundled memory-* skills,
    and adds the memory protocol so the agent searches and saves proactively.
    See docs/connecting-agents.md for the manual per-agent recipes.
    """
    installers = {"claude-code": _install_claude_code, "kimi-code": _install_kimi_code}
    installer = installers.get(agent)
    if installer is None:
        typer.echo(
            f"Unknown agent '{agent}'. Supported: {', '.join(sorted(installers))}. "
            "Other hosts: see docs/connecting-agents.md.",
            err=True,
        )
        raise typer.Exit(2)

    if (
        not dry_run
        and not yes
        and not typer.confirm(f"Configure {agent} for {url}?", default=False)
    ):
        raise typer.Abort()
    try:
        installer(url, token, dry_run=dry_run)
    except InstallError as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1)
    if not dry_run:
        typer.echo("Done. Verify with your agent: 'List my Basic Memory projects'.")

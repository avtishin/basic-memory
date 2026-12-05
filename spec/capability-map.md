# Capability Map: Hosted Web UI + MCP Endpoint Authentication

**Status:** approved 2026-12-05
**Derived from:** docs/superpowers/specs/2026-12-05-hosted-ui-and-mcp-auth-design.md
(supersedes the user-story format draft docs/specs/SPEC-HOSTED-UI-AND-MCP-AUTH.md)

| Module id | Responsibility | Depends on |
|---|---|---|
| `serve-auth` | `basic-memory serve` command: combined ASGI app (REST API `/v2`+`/proxy`, FastMCP mounted at `/mcp`, UI static mount), static bearer-token auth, fail-closed startup, internal MCP→API token injection, Dockerfile + railway.toml + deploy docs | — |
| `web-ui` | React + Vite + TypeScript SPA in `ui/`: login, project sidebar with full project lifecycle, folder tree, note list, search, note view/edit/create/delete, status page; consumed by `serve-auth`'s static mount and Docker stage | `serve-auth` |

Build order: `serve-auth` → `web-ui`

Boundary contract: `web-ui` talks only to the existing REST API v2 paths (`/v2/...`)
with `Authorization: Bearer <token>`; `serve-auth` owns authentication, static
serving, and any thin API additions the UI needs (owned by the provider module
per the map rule — endpoint gaps are specified in `SPEC-serve-auth.md`).

## V2 backlog (agreed 2026-12-06, not yet specified)

| Module id | Responsibility | Depends on |
|---|---|---|
| `agent-onboarding` | Connection recipes + installer (`bm install --agent ...`) for non-Claude agent runtimes (Kimi Code, GLM, MiniMax, Cursor, OpenCode, ...) so every MCP-capable agent collects memory into the same hosted `/mcp` with the same token | `serve-auth` |
| `skills-library` | Skills as notes in a dedicated project: one source of truth, synced like memory (cloud/git), materialized per-agent (`~/.claude/skills/`, `~/.kimi-code/skills/`, codex format, ...) by a CLI command; builds on the existing `skills/memory-*` canon and `scripts/build_skills_dist.py` | `serve-auth` |

Build order (V2): independent of each other; both after `serve-auth` ships.

Explicitly deferred beyond V2 (user decision 2026-12-06): the self-learning
pipeline (memory → curated skill drafts). `skills-library` ships sync/install
only; curation from memory is a separate future spec.

# SPEC-HOSTED-UI-AND-MCP-AUTH: Hosted Web UI and MCP Endpoint Authentication

**Status:** SUPERSEDED — canonical specs now live in `spec/` (agent-skills format):
`spec/capability-map.md`, `spec/SPEC-serve-auth.md`, `spec/SPEC-web-ui.md`.
Kept for the user-story inventory and discussion history.
**Date:** 2026-12-05
**Derived from:** docs/superpowers/specs/2026-12-05-hosted-ui-and-mcp-auth-design.md (approach
discussion, alternatives, and rationale live there; this document is the implementation contract)

## Problem Statement

Basic Memory is deployed to Railway as a single Docker service running the MCP server over
streamable HTTP. Two problems, from the operator's perspective:

1. The `/mcp` endpoint has no authentication. Anyone who can reach the port can call every MCP
   tool, including write and delete tools. The code only prints a warning on non-loopback binds,
   and the deploy config tells operators to rely on private networking or an external proxy. The
   moment a public domain is attached, the entire knowledge base is exposed.
2. There is no human-facing interface. The owner of a hosted instance cannot see, search, edit, or
   clean up their memory without connecting an MCP client.

## Solution

One authenticated HTTP surface, served by a single process, that exposes the MCP endpoint, the
existing REST API, and a new management web UI:

- A new CLI command, `basic-memory serve`, runs the combined server. A single static bearer token
  (configured via environment) protects everything: MCP clients send it as an Authorization header,
  the web UI asks for it on a login screen.
- The server refuses to start on a non-loopback bind without a token — misconfiguration fails
  closed instead of warning and proceeding.
- The web UI gives the owner full management of their memory from a browser: projects (including
  create and delete), folder tree, note list, search, note reading and markdown editing, note
  creation and deletion, and a per-project status page. Dark, dense, inspired by the "Hermes
  Knowledge" reference app.
- Local, single-user workflows are untouched: stdio MCP, in-process ASGI routing, and loopback
  HTTP binds without a token keep working exactly as before.

## User Stories

1. As a hosted-instance owner, I want the MCP endpoint to reject unauthenticated requests, so that
   strangers on the internet cannot read or modify my knowledge base.
2. As a hosted-instance owner, I want to configure one token via an environment variable, so that
   securing the instance requires no code or proxy setup.
3. As a hosted-instance owner, I want the server to refuse to start publicly without a token, so
   that a forgotten variable can never silently expose my data.
4. As a hosted-instance owner, I want a clear startup error naming the missing variable, so that I
   can fix the configuration in one step.
5. As an MCP client user (Claude Code and similar), I want to authenticate with a static
   Authorization header, so that my existing client configuration works against the hosted server.
6. As a local user, I want stdio MCP and loopback HTTP to work without any token, so that my
   single-machine workflow is unchanged.
7. As a local user, I want the legacy `mcp --transport streamable-http` command to keep its
   current warn-only behavior, so that nothing I run today breaks.
8. As a browser user, I want a login screen that accepts my token, so that I can use the UI
   without tools.
9. As a browser user, I want my session to survive page reloads, so that I am not re-prompted on
   every visit.
10. As a browser user, I want an invalid or expired token to send me back to the login screen, so
    that I always understand why requests fail.
11. As a knowledge-base owner, I want to see all my projects in a sidebar, so that I can switch
    between knowledge domains quickly.
12. As a knowledge-base owner, I want to create a project from the UI, so that I can start a new
    knowledge domain without shell access.
13. As a knowledge-base owner, I want UI-created projects to land inside the hosted data volume by
    default, so that their files persist with the rest of my data.
14. As a knowledge-base owner, I want to delete a project with a typed confirmation, so that I
    cannot remove a knowledge domain by misclick.
15. As a knowledge-base owner, I want to browse a project's folder tree, so that I can navigate my
    notes the way they are organized on disk.
16. As a knowledge-base owner, I want a note list per folder with titles, so that I can scan what
    a folder contains.
17. As a knowledge-base owner, I want to search across a project from the UI, so that I can find
    notes without knowing where they live.
18. As a knowledge-base owner, I want to read a note rendered as markdown, so that links,
    observations, and formatting are legible.
19. As a knowledge-base owner, I want to edit a note's raw markdown and save it, so that I can fix
    or extend knowledge from the browser.
20. As a knowledge-base owner, I want to create a new note with title, folder, and body, so that I
    can capture knowledge without an agent.
21. As a knowledge-base owner, I want to delete a note with confirmation, so that I can clean up
    stale knowledge.
22. As a knowledge-base owner, I want a status page per project showing index/sync state, so that
    I can tell whether the instance is healthy and current.
23. As an operator, I want the whole surface (UI, API, MCP) served by one process on one port, so
    that the Railway deployment stays a single service with a single volume.
24. As an operator, I want the Docker image to contain the built UI, so that deployment needs no
    extra build steps.
25. As a pip-install user, I want `serve` to work without the UI bundle (API and MCP still
    functional, placeholder page at the root), so that the Python package stays node-free.
26. As a maintainer, I want MCP tools to keep working in hosted mode without auth exemptions, so
    that the internal MCP→API hop cannot become an auth bypass.
27. As a maintainer, I want UI needs met by thin additions to existing API routers, so that the UI
    introduces no parallel business logic.

## Implementation Decisions

**Topology and entry point**

- One process serves everything: the existing FastAPI application, the FastMCP app mounted into it
  at `/mcp` (streamable HTTP transport), and the UI static bundle at `/` with SPA fallback to
  `index.html`.
- A new Typer command `serve` (host/port options, defaults loopback:8000) builds the combined app
  and runs it under uvicorn. The legacy `mcp` command is unchanged.
- The combined server applies the same force-local routing environment overrides as the current
  HTTP MCP path, so hosted mode never routes through cloud.
- FastAPI lifespan and the FastMCP sub-app lifespan must both initialize and shut down cleanly;
  the exact composition mechanism is verified against FastMCP 4.2.6 (`http_app()` returns a
  Starlette app with its own lifespan).

**Authentication**

- New config field `auth_token` (env `BASIC_MEMORY_AUTH_TOKEN`), validated non-empty when set,
  never logged.
- `/mcp`: FastMCP is constructed with `StaticTokenVerifier` when a token is configured.
- API: an ASGI middleware guards the existing route prefixes `/v2` and `/proxy` with a
  constant-time Bearer comparison. No new `/api` prefix is introduced; the SPA calls `/v2/...`
  paths directly. Static UI assets and the login screen are exempt.
- Fail-closed: `serve` exits with a clear error when binding a non-loopback host without a token.
  There is deliberately no `--allow-insecure` opt-out; operators of existing tokenless
  private-networking deploys must set the token when upgrading. This is an accepted migration
  break, documented in the deploy docs.
- Internal hop: the in-process httpx ASGI client used by MCP tools injects
  `Authorization: Bearer <auth_token>` from config when a token is set. The header is added inside
  the process, so it cannot be spoofed from the network, and no middleware exemptions exist.
- SPA token storage: `localStorage`; any 401 returns the UI to the login screen. (An HttpOnly
  cookie session can replace this when OAuth arrives.)

**Web UI (`ui/`, React + Vite + TypeScript)**

- Screens: login; shell with project sidebar; project view (folder tree, note list, search);
  note view (rendered markdown) with raw-markdown edit and save; new note (title, folder, body);
  delete note and delete project with confirmation; project create; per-project status page.
- Project creation defaults the filesystem path to `$BASIC_MEMORY_PROJECT_ROOT/<slug>` when none
  is given; project deletion uses the existing API semantics.
- Data layer: a small typed fetch client over the v2 API; keep dependencies minimal.
- The UI consumes existing v2 endpoints (projects, status/info, directories, search, resource,
  write, graph). Gaps are filled with thin routers over existing services — candidates found
  during planning: none blocking; single-entity delete already exists in the knowledge router.

**Packaging and deployment**

- Multi-stage Dockerfile: a node build stage produces the UI bundle; the Python image copies it
  in. The PyPI wheel does NOT ship the UI; `serve` without a bundle serves a "UI not built"
  placeholder at `/` while API and `/mcp` remain functional.
- `railway.toml` start command switches to `serve`; its comments and the deploy docs gain a
  migration note: set `BASIC_MEMORY_AUTH_TOKEN` before redeploying.
- Root justfile gains UI build/check targets wired into the package-check family.

## Testing Decisions

**What makes a good test here:** test external behavior at the HTTP boundary — status codes,
response bodies, real MCP handshakes — never middleware internals or component internals.

**The seam (one, at the highest point):** the composed ASGI application produced for `serve`,
exercised over in-process HTTP (the same pattern the existing integration suite uses with httpx).
Everything — auth on `/mcp`, auth on `/v2`, internal MCP→API hop, static fallback — is observable
at this one seam.

- Integration tests (`test-int/`, real implementations, no mocks): boot the combined app on
  loopback; assert `/mcp` rejects without a token and completes a real MCP handshake with one;
  assert `/v2` endpoints 401 without and 200 with the token; assert a tool call through the
  mounted MCP server succeeds end-to-end in hosted mode (proving the internal hop); assert `/`
  serves the placeholder page when no bundle is present.
- Unit tests: config field validation (empty token rejected, env override works); fail-closed
  startup rule (non-loopback without token exits, loopback without token starts); middleware
  accept/reject paths.
- Prior art: existing `test-int/` HTTP API tests and the MCP smoke test; CLI startup-rule tests
  follow the existing Typer command test patterns.
- UI: typecheck, lint, and build in CI only; no browser e2e in v1.
- The 100% coverage policy applies to all new Python code.
- Existing suites must stay green untouched: stdio MCP, in-process ASGI client, legacy `mcp`
  HTTP command.

## Out of Scope

- OAuth, multi-user, roles, sessions. The auth seam must not preclude adding OAuth later.
- UI: snapshots, graph visualization, importers, schema tooling, cloud workspace management.
- Changes to the legacy `mcp` command behavior or to cloud-product auth.
- Browser end-to-end tests for the UI.
- Shipping the UI bundle in the PyPI wheel.

## Further Notes

- The reference screenshot ("Hermes Knowledge") is inspiration for density and layout, not a
  pixel-level target.
- The single Railway volume (SQLite index + markdown files + config) attaches to one service;
  this is why the topology is one process and why UI-created projects must default into
  `BASIC_MEMORY_PROJECT_ROOT`.
- Migration break is intentional and user-approved: upgrading a tokenless Railway deployment to
  the new start command fails closed until `BASIC_MEMORY_AUTH_TOKEN` is set.

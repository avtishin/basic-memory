# Implementation Plan: Hosted Web UI + MCP Endpoint Authentication

Source specs: spec/capability-map.md, spec/SPEC-serve-auth.md, spec/SPEC-web-ui.md
Task list target: tasks/todo.md (default; no external tracker designated)

## Overview

Two modules in dependency order. `serve-auth` turns the existing in-process FastAPI app into a
publicly servable, token-authenticated surface (`basic-memory serve`): REST API at `/v2`+`/proxy`,
FastMCP mounted at `/mcp`, static UI mount at `/`, fail-closed startup without a token on public
binds. `web-ui` is a React+Vite SPA in `ui/` consuming `/v2` with the same token, shipped inside
the Docker image only.

## Architecture Decisions

- **Lifespan composition (verified against FastMCP 4.2.6):** `FastMCP.http_app()` returns
  `StarletteWithLifespan` (a Starlette subclass carrying its lifespan). Starlette `Mount` does
  NOT run a mounted app's lifespan, so the combined FastAPI app must compose lifespans
  explicitly: an `asynccontextmanager` that enters both the existing API lifespan (container,
  DB, watch coordinator) and `mcp_app.lifespan`. This is the standard FastMCP embedding pattern.
- **Auth enforcement in two places, one token:** FastMCP `StaticTokenVerifier` guards `/mcp`;
  a small ASGI middleware guards `/v2` and `/proxy` with constant-time Bearer comparison.
  Static UI and the login screen are exempt.
- **Internal hop:** the in-process httpx ASGI client (`mcp/async_client.py`) injects
  `Authorization: Bearer <auth_token>` from config when set — added inside the process, not
  spoofable, no middleware exemptions.
- **No new `/api` prefix; no `--allow-insecure` flag** (accepted migration break for tokenless
  Railway deploys; documented).
- **UI ships in the Docker image only**; pip installs get a placeholder page at `/`.
- **Pure decision functions where possible** (fail-closed rule, token check) so unit tests stay
  trivial and the 100% coverage policy is cheap to hold.

## Phases and Checkpoints

### Phase 1 — serve-auth (Tasks 1–7)
Vertical core first (Tasks 1–2 give a running authenticated-capable server), then each auth
concern as its own slice with its tests. Checkpoint after Task 5: hosted-mode MCP tool call
works end-to-end. Checkpoint after Task 7: module deployable to Railway.

### Phase 2 — web-ui (Tasks 8–17)
Task 8 is a static-HTML mockup design gate (`tasks/mockups/`, throwaway, can run during
Phase 1): the human approves the look before any SPA code; approved mockups are the visual
contract for the screen tasks. Then scaffold + login (walking skeleton against the real
server), one screen/slice per task. Checkpoint after Task 13: full note workflow usable.
Checkpoint after Task 17: image serves the UI; `just package-check` green.

## Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Lifespan composition subtly wrong (watch coordinator or MCP session manager not started) | High | Task 2 includes an integration test that boots the composed app and performs a real MCP handshake + a `/v2` call in one session |
| Auth middleware breaks in-process MCP→API calls (401 storm in hosted mode) | High | Dedicated Task 5 with an end-to-end hosted-mode tool-call test before any UI work |
| Existing suites regress (stdio MCP, ASGI client, legacy `mcp` command) | High | Boundary rule: legacy behavior byte-identical; run touched suites at every checkpoint; full `just test` before ship |
| JS toolchain creep (deps, CI time) | Med | Minimal-deps boundary in SPEC-web-ui; `ui-check` is the only CI gate; wheel stays node-free |
| FastMCP pin (4.2.6) API drift on upgrade | Low | Version pinned in pyproject; integration seam tests catch behavior changes |

## Open Questions

- None blocking. UI micro-choices (router, markdown renderer, editor widget, lint tool) are
  builder's calls recorded in SPEC-web-ui.

## Parallelization

Mostly sequential (single integration branch, dependency chain serve-auth → web-ui). Safe
parallels: Task 7 docs can overlap Task 6; UI screen tasks 10–15 could parallelize after the
scaffold (Task 8) and shell (Task 9) land, if multiple sessions are used.

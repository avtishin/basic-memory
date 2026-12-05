# Hosted Web UI + MCP Endpoint Authentication — Design

Date: 2026-12-05
Status: approved direction, pre-plan

## Intent and why

Basic Memory is deployed to Railway as a single Docker service running
`basic-memory mcp --transport streamable-http`. Two problems:

1. **The `/mcp` endpoint has no authentication.** Anyone who can reach the port
   can call every MCP tool, including `bm_write`, `bm_delete`, and
   `bm_project_create`. The code only prints a warning when binding a
   non-loopback host (`src/basic_memory/cli/commands/mcp.py`), and `railway.toml`
   tells operators to rely on private networking or an external proxy. Once a
   public domain is attached, the knowledge base is fully exposed.
2. **There is no human-facing interface.** The owner of a hosted instance
   cannot see, search, edit, or clean up their memory without an MCP client.

We want one coherent change: a single authenticated HTTP surface that serves
the MCP endpoint, the existing REST API, and a new management web UI
(reference: the "Hermes Knowledge" / Agentix Notes style app — projects in a
sidebar, folder tree, note list with search, full note management).

## Goals

- A static bearer token (env-configured) protects `/mcp`, the REST API, and
  the UI on a hosted instance.
- One process serves everything: REST API v2, mounted FastMCP app at `/mcp`,
  and the UI static bundle.
- Web UI v1 with **full management**: projects, notes (browse folders, read,
  create, edit markdown, delete), search, and a sync/index status page.
- Local, single-user workflows stay unchanged: stdio MCP, in-process ASGI
  routing, loopback HTTP binds without a token.
- Railway deploy becomes safe to expose on a public domain once a token is set.

## Non-goals (v1)

- OAuth / multi-user / roles. The token model is single-owner. The auth seam
  must allow adding OAuth later without reshaping the app.
- Snapshots, graph visualization, importers, schema tooling in the UI.
- Replacing the existing `basic-memory mcp` transports or the cloud product's
  auth.

## Anti-goals

- Exposing the API publicly with auth disabled by accident. Misconfiguration
  must fail closed, not warn and proceed (for the new hosted mode).
- A second Railway service. The volume (SQLite index + markdown files +
  config) attaches to one service; the combined server must be one process.
- Breaking the MCP-stdio path or the httpx ASGI in-process client pattern.

## Constraints

- FastMCP is pinned at `4.2.6`. It provides `FastMCP.http_app()` (returns a
  Starlette ASGI app mountable inside FastAPI) and
  `fastmcp.server.auth.providers.jwt.StaticTokenVerifier` for bearer-token
  verification. Both were verified against the installed version.
- The FastAPI app (`src/basic_memory/api/app.py`) currently never listens on a
  socket; MCP tools reach it through `httpx.ASGITransport`
  (`src/basic_memory/mcp/async_client.py`). Exposing it over HTTP is new and
  must reuse the existing composition root (`ApiContainer`), lifespan, and
  watch coordinator — not duplicate them.
- Existing v2 routers already cover the UI's needs: projects CRUD + status
  (`project_router`), note write (`note_write_router`), entity create/delete,
  directory listing (`directory_router`), search (`search_router`,
  `scoped_search_router`), resources (`resource_router`), graph
  (`knowledge_router /graph`). Gaps (e.g. a single-note delete endpoint, if
  missing) are added as thin routers over existing services.
- House rules: Python 3.12+, full type annotations, ruff, `ty`/pyright, 100%
  coverage policy, Alembic for any schema change (none expected here).
- `main` requires PRs; semantic PR titles; DCO sign-off.

## Approaches considered

**Authentication**
- **A. Static bearer token from config/env (chosen).** One token protects
  `/mcp` (Authorization header, verified by FastMCP `StaticTokenVerifier`) and
  the API/UI (same token, sent as a Bearer header by the SPA after a login
  screen). Fits the single-owner product model; MCP clients (Claude Code,
  etc.) can send static headers. OAuth can be layered on the same seam later.
- B. Full OAuth now — rejected: cloud-product scope, weeks of work, overkill
  for a single-owner self-hosted instance.
- C. External authenticating proxy (Caddy/oauth2-proxy on Railway) — rejected
  as the primary mechanism: we are already opening the API for the UI, so
  in-app auth gives a coherent login UX and one enforcement point. Remains
  possible as an extra layer; docs may mention it.

**UI stack**
- **1. React + Vite + TypeScript SPA (chosen)**, built in Docker, served as
  static files by FastAPI with SPA fallback. Matches the reference's richness
  (folder tree, list + preview, markdown editor, search). Cost: a JS toolchain
  in the repo, isolated under `ui/`.
- 2. HTMX + Jinja — rejected: no build step, but the reference-level UI
  (editor, live search, tree navigation) is painful without a component model.
- 3. NiceGUI/Reflex — rejected: extra framework dependency, less control over
  look and feel.

**Topology** — one process is effectively forced by the single Railway volume
and is also the simplest auth story (one middleware). The FastAPI app mounts
the FastMCP ASGI app at `/mcp`; a new CLI command starts uvicorn on it.

## Design

### 1. Configuration

- New config field `auth_token: str | None` on the config model
  (`config_models.py`), env `BASIC_MEMORY_AUTH_TOKEN`. Managed like other
  settings (`bm config set auth_token ...` works, but env is the documented
  path on Railway). Never logged; redaction list updated if one exists.
- No new token format: any opaque string ≥ 32 chars recommended; validated
  non-empty when set.

### 2. Combined server: `basic-memory serve`

New CLI command `basic-memory serve --host 0.0.0.0 --port $PORT`:

1. Creates the FastAPI app via the existing `api/app.py` factory.
2. Mounts `mcp.http_app()` at `/mcp` (streamable-http transport). When
   `auth_token` is set, the FastMCP instance is constructed with
   `StaticTokenVerifier` so `/mcp` rejects unauthenticated calls with 401.
3. Adds an auth middleware protecting the existing API route prefixes
   `/v2` and `/proxy` (Bearer token compare, constant-time). No new `/api`
   prefix is introduced: existing routers and in-process clients keep their
   paths, and the SPA calls `/v2/...` directly. Static UI assets and the
   login page are exempt; everything else 401s without a valid token.
4. Serves the built UI bundle (`ui/dist`, baked into the Docker image) at
   `/` with SPA fallback to `index.html`.
5. Sets `BASIC_MEMORY_FORCE_LOCAL`-style routing exactly like the current
   `mcp` HTTP path does, so hosted mode never routes through cloud.

**In-process MCP→API hop:** MCP tools reach the API through
`httpx.ASGITransport` (`mcp/async_client.py`) with no Authorization header —
under the new middleware every MCP tool call would 401 in hosted mode. The
local ASGI client therefore injects `Authorization: Bearer <auth_token>`
from config when a token is set. This is not spoofable from the network
(the header is added inside the process) and requires no middleware
exemptions.

**Fail-closed rule (strict, no opt-out):** `serve` refuses to start on a
non-loopback host without `auth_token` set, exiting with a clear error that
names `BASIC_MEMORY_AUTH_TOKEN`. Loopback without a token stays allowed for
local use. There is deliberately no `--allow-insecure` flag: a tokenless
private-networking deployment must set a token (or keep running the legacy
command) — the maintainers accept this migration break. The existing
`basic-memory mcp --transport streamable-http` command keeps its current
warn-only behavior for backwards compatibility, but `railway.toml` switches
to `serve`, and the deploy docs carry a migration note: set
`BASIC_MEMORY_AUTH_TOKEN` before redeploying.

Lifespan note: `mcp.http_app()` carries its own lifespan; FastAPI mount must
compose both lifespans (FastAPI `lifespan=` chaining or serving the MCP app
under a route with its lifespan propagated — the builder verifies the exact
mechanism against FastMCP 4.2.6 docs; both apps must initialize and shut down
cleanly).

### 3. UI (`ui/` — React + Vite + TypeScript)

Dark, dense, reference-inspired. Screens for v1:

- **Login**: token input → stored in `localStorage`, sent as
  `Authorization: Bearer` on every API call; 401 anywhere returns to login.
- **Shell**: left sidebar with projects (from `GET /v2/projects/`), plus
  status entry. Project view has: folder tree (directory router), note list,
  search box.
- **Project lifecycle**: create and delete projects from the UI. On a hosted
  instance a UI-created project defaults to
  `$BASIC_MEMORY_PROJECT_ROOT/<slug>` (the volume) when no explicit path is
  given; the existing `POST /v2/projects/` and `DELETE /v2/projects/{id}`
  endpoints define the semantics. Delete requires typed confirmation.
- **Note view/edit**: rendered markdown + raw editor (a textarea-based editor
  with preview is acceptable for v1; a CodeMirror/Monaco integration is a
  builder's choice if trivial), save via the existing write endpoint,
  delete with confirmation.
- **New note**: title + folder + markdown body.
- **Status page**: per-project index/sync status
  (`GET /v2/projects/{id}/status`, `/info`).

Data layer: a small typed fetch client; TanStack Query optional (builder's
call — keep dependencies minimal). No client-side routing library requirement
beyond what Vite/React Router minimal setup needs.

### 4. API gaps

The builder audits UI needs against existing v2 routers and adds only what's
missing, as thin routers over existing services (candidates: single-note
delete by path/permalink, folder listing shape for the tree, a lightweight
"me/auth check" endpoint for the login screen). Any new endpoint ships with
unit tests per the 100% coverage policy.

### 5. Build, packaging, CI

- `ui/` has its own `package.json`, `justfile`, lint/format (eslint/prettier
  or biome — builder's call, one tool only).
- Root `justfile`: `just ui-build`, `just ui-check`, and a
  `package-check-ui` target wired into `just package-check`.
- Dockerfile: multi-stage — node build stage produces `ui/dist`; the Python
  image copies it in. **The wheel does not ship the UI**: PyPI releases stay
  node-free, and a pip-installed `bm serve` without a built bundle serves a
  plain "UI not built" page at `/` (API and `/mcp` still work).
- `railway.toml`: start command becomes `basic-memory serve --host 0.0.0.0
  --port ${PORT}`; comments updated to say the instance is safe to expose once
  `BASIC_MEMORY_AUTH_TOKEN` is set.
- Docs: deployment section describing token setup, MCP client configuration
  with an Authorization header, and the private-networking alternative.

### 6. Testing

- Unit: token verification for API middleware (401/200 paths), fail-closed
  startup rule, config field validation.
- Integration (`test-int/`): boot the combined app on a loopback port; assert
  `/mcp` rejects without token and accepts with it (real MCP handshake), API
  CRUD round-trip with token, UI static fallback serves `index.html`.
- UI: minimal — typecheck + lint + build in CI. Browser e2e is out of scope
  for v1.
- Existing suites must stay green untouched: stdio MCP, ASGI in-process
  client, `mcp` HTTP command.

## Decisions made by the author (not the user)

- One-process topology (forced by Railway volume; also simplest auth).
- New `serve` command instead of changing `mcp` command semantics.
- Fail-closed applies to the new hosted mode only; legacy HTTP `mcp` keeps
  warn-only.
- No `/api` prefix: auth middleware guards the existing `/v2` and `/proxy`
  paths; the SPA calls `/v2/...` directly.
- The in-process ASGI client authenticates with the configured token
  (solves the internal MCP→API hop without middleware exemptions).
- UI ships in the Docker image only, not the PyPI wheel.
- Token in `localStorage` for the SPA (acceptable for a single-owner tool;
  HttpOnly cookie session can come with OAuth later).
- English for code/docs; UI copy in English.

## Decisions made by the user

- Static bearer token now, OAuth later (not proxy-based auth).
- React + Vite + TypeScript SPA (not HTMX or Python-driven UI).
- Strict fail-closed for `serve` with **no** `--allow-insecure` opt-out;
  tokenless Railway deploys must set `BASIC_MEMORY_AUTH_TOKEN` on upgrade.
- Full project lifecycle in UI v1, including create (path defaults under
  `BASIC_MEMORY_PROJECT_ROOT`) and delete.

## Left to the builder

- Exact FastAPI ↔ FastMCP lifespan composition mechanism (verify against
  FastMCP 4.2.6).
- UI component library or hand-rolled CSS; markdown renderer choice.
- Whether entity delete endpoint already exists or needs a thin addition.
- Editor widget depth (plain textarea+preview vs CodeMirror).
- Test file layout within existing conventions.

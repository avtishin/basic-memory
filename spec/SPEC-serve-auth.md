# Spec: serve-auth — Combined Authenticated Server — V1

Module of: spec/capability-map.md (build order 1 of 2)

## Objective

Give Basic Memory a single authenticated HTTP surface so a hosted (Railway) instance can be
exposed on a public domain without leaking the knowledge base, and so a web UI has an API and a
static home.

Today: `basic-memory mcp --transport streamable-http` serves FastMCP with **no authentication**
(warn-only on non-loopback binds, `src/basic_memory/cli/commands/mcp.py`), and the FastAPI app
(`src/basic_memory/api/app.py`) never listens on a socket — MCP tools reach it in-process via
`httpx.ASGITransport` (`src/basic_memory/mcp/async_client.py`).

After this module:

- `basic-memory serve --host 0.0.0.0 --port $PORT` runs one process serving the REST API
  (`/v2`, `/proxy`), the FastMCP app mounted at `/mcp` (streamable HTTP), and a static UI mount
  at `/` (placeholder page when no bundle is present).
- One static bearer token (`BASIC_MEMORY_AUTH_TOKEN`) protects `/mcp` and the API.
- `serve` refuses to start on a non-loopback bind without a token (fail closed, no opt-out).
- Local workflows are unchanged: stdio MCP, in-process ASGI routing, loopback HTTP without a
  token, and the legacy `mcp` HTTP command's warn-only behavior.

User stories (from the approved design): hosted-instance owner secures the instance with one env
var and gets a clear startup error when it's missing; MCP client users authenticate with a static
Authorization header; maintainers keep the internal MCP→API hop working without auth exemptions
or spoofable bypasses; operators keep a single Railway service and volume.

## Tech Stack

- Python 3.12+, FastAPI (existing app + `ApiContainer` composition root), uvicorn (already via
  `fastapi[standard]`), Typer CLI.
- FastMCP `==4.2.6` (pinned in `pyproject.toml`): `FastMCP.http_app()` returns a Starlette ASGI
  app; `fastmcp.server.auth.providers.jwt.StaticTokenVerifier` verifies bearer tokens. Both
  verified against the installed version.
- No new Python runtime dependencies expected.

## Commands

```
Install:      just install
Static check: just fast-check          # ruff fix + format + ty typecheck
Unit tests:   just fast-test tests/<paths>
Integ tests:  just fast-test test-int/<paths>
Full gate:    just test                # SQLite + Postgres, CI parity
Serve (dev):  uv run basic-memory serve --host 127.0.0.1 --port 8000
```

## Project Structure

```
src/basic_memory/cli/commands/serve.py   → new Typer command (thin; delegates)
src/basic_memory/api/                    → combined-app assembly lives beside app.py
src/basic_memory/mcp/                    → FastMCP instance gains optional token verifier;
                                           async_client injects configured token
src/basic_memory/config_models.py        → auth_token field
tests/                                   → unit tests (startup rule, config, middleware)
test-int/                                → composed-app HTTP tests (the seam)
Dockerfile                               → multi-stage: UI build stage + copy (stage shared
                                           with web-ui module; placeholder until then)
railway.toml                             → start command switches to serve
docs/                                    → deploy docs: token setup, client config, migration
```

## Code Style

House style (AGENTS.md / ENGINEERING_STYLE.md) applies. Illustrative shape for the startup rule —
a pure, testable decision function, fail-fast, no silent fallback:

```python
def require_auth_for_public_bind(host: str, auth_token: str | None) -> None:
    """Refuse to serve a public bind without authentication."""
    if auth_token is None and not is_loopback_host(host):
        raise typer.Exit(  # message names BASIC_MEMORY_AUTH_TOKEN
            code=2
        )
```

Conventions: full type annotations, Pydantic v2 at boundaries, constant-time token comparison,
decision-point comments (Trigger/Why/Outcome) on the fail-closed gate and the token injection.

## Testing Strategy

**The seam (one, highest):** the composed ASGI app, exercised over in-process HTTP exactly like
the existing `test-int/` suite. Everything observable there: `/mcp` 401 without token and real
MCP handshake with it, `/v2` 401/200, an end-to-end MCP tool call in hosted mode (proves the
internal hop), `/` placeholder.

- Unit (`tests/`): config field validation (empty token rejected; env override); fail-closed rule
  (non-loopback without token exits; loopback without token starts); middleware accept/reject.
- Integration (`test-int/`): as above; real implementations, no mocks.
- Prior art: existing `test-int/` HTTP API tests, MCP smoke test, Typer command tests.
- 100% coverage policy applies to all new code; existing suites stay green untouched.

## Boundaries

- Always: run `just fast-check` + targeted `just fast-test` before commits; keep stdio MCP and
  the legacy `mcp` command behavior byte-identical; constant-time token comparison.
- Ask first: new Python dependencies; changes to existing v2 route paths; Dockerfile base-image
  changes; anything touching cloud routing.
- Never: log the token; add an `--allow-insecure` opt-out; exempt the internal hop via
  network-spoofable signals (headers set by clients); weaken existing auth-less local flows.

## Success Criteria

1. `serve` on a non-loopback host without `BASIC_MEMORY_AUTH_TOKEN` exits non-zero with an error
   naming the variable; with a loopback host it starts.
2. With a token set: requests to `/v2/...` and `/proxy/...` without/with a wrong token → 401;
   with the token → normal responses.
3. With a token set: an MCP client without the token is rejected at `/mcp`; with the token it
   completes initialization and a real tool call (e.g. search) succeeds end-to-end.
4. Without a token on loopback: `/v2/...` responds without auth (local dev unchanged).
5. `/` serves a placeholder page when no UI bundle is present; API and `/mcp` unaffected.
6. `railway.toml` starts `serve`; deploy docs describe token setup + migration note.
7. `just fast-check` and the touched test suites pass; no changes to stdio/legacy behavior.

## Out of Scope (Deferred)

- OAuth / sessions / multi-user — V2; the auth seam must not preclude it.
- UI bundle in the PyPI wheel — deferred; wheel stays node-free (placeholder page instead).
- Playwright/browser e2e — deferred until the UI stabilizes (decided during seam discussion).
- Rate limiting, token rotation, multiple tokens — V2 hardening.
- Snapshots/graph/importers in the UI — web-ui module V2 backlog.

## Open Questions

- None blocking. Builder verifies the FastAPI↔FastMCP lifespan composition mechanism against
  FastMCP 4.2.6 docs during planning.

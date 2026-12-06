"""Hosted `serve` assembly: one process serving the REST API, MCP, and the web UI.

The hosted app reuses the module-level FastAPI application from
``basic_memory.api.app`` (routers, middleware, exception handlers) and adds:

- the FastMCP streamable-HTTP app mounted at ``/mcp`` with its lifespan
  composed into the API lifespan (Starlette mounts never run a sub-app's
  lifespan, so both are entered explicitly);
- the web UI bundle at ``/`` when built, or a placeholder page otherwise.

Authentication (Task 3/4 of tasks/todo.md) hooks in here as well: the fail-closed
startup rule lives in this module so both the CLI and tests share one decision.
"""

from contextlib import asynccontextmanager
import hmac
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from loguru import logger
from starlette.routing import Mount, Route
from starlette.types import ASGIApp, Receive, Scope, Send

from basic_memory.config_models import BasicMemoryConfig
from basic_memory.utils import is_loopback_host

PLACEHOLDER_PAGE = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>Basic Memory</title></head>
<body style="background:#0b0d10;color:#e6e9ee;font-family:sans-serif;display:grid;place-items:center;min-height:100vh;margin:0">
  <div style="text-align:center">
    <h1>Basic Memory</h1>
    <p>UI not built. The REST API (<code>/v2</code>) and MCP endpoint (<code>/mcp</code>) are running.</p>
    <p>Build the web UI with <code>just ui-build</code> or use the Docker image, which ships it.</p>
  </div>
</body>
</html>
"""


class HostedAuthRequiredError(RuntimeError):
    """A public bind was requested without BASIC_MEMORY_AUTH_TOKEN."""


# Path prefixes the hosted bearer token guards. The MCP mount authenticates via
# FastMCP's own token verifier; static UI and the login screen stay open.
GUARDED_PREFIXES = ("/v2", "/proxy")

# Exact paths guarded alongside the prefixes: the FastAPI schema surface ships
# enabled on the shared app, and an auth-hardened public bind must not serve it
# anonymously.
GUARDED_EXACT_PATHS = frozenset({"/docs", "/redoc", "/openapi.json"})


class BearerAuthMiddleware:
    """Pure ASGI bearer-token gate for the hosted API surface.

    With no token configured (loopback/local mode) every request passes
    through. With a token, guarded prefixes require
    ``Authorization: Bearer <token>``; the comparison is constant-time so the
    token cannot be probed byte-by-byte.
    """

    def __init__(self, app: ASGIApp, auth_token: str | None) -> None:
        self._app = app
        self._expected = f"Bearer {auth_token}".encode() if auth_token else None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        guarded = path.startswith(GUARDED_PREFIXES) or path in GUARDED_EXACT_PATHS
        if self._expected is None or scope["type"] != "http" or not guarded:
            await self._app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        provided = headers.get(b"authorization", b"")
        if not hmac.compare_digest(provided, self._expected):
            response = JSONResponse(
                {"detail": "Missing or invalid bearer token"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return

        await self._app(scope, receive, send)


def require_auth_for_public_bind(host: str, auth_token: str | None) -> None:
    """Fail closed when serving a non-loopback bind without a token.

    Trigger: `basic-memory serve` startup with a non-loopback --host.
    Why: the hosted surface exposes every MCP tool and API route; a missing
         token must never degrade to "warn and proceed" on a public bind.
    Outcome: raises HostedAuthRequiredError naming BASIC_MEMORY_AUTH_TOKEN;
             loopback binds without a token stay allowed for local use.
    """
    if auth_token is None and not is_loopback_host(host):
        raise HostedAuthRequiredError(
            f"Refusing to serve on {host} without authentication. "
            "Set BASIC_MEMORY_AUTH_TOKEN (or bind to 127.0.0.1 for local use)."
        )


class _ExactMcpPath:
    """Forward ``/mcp`` (no trailing slash) to the mounted MCP app.

    Starlette answers an exact ``/mcp`` request to a ``Mount("/mcp")`` with a
    307 redirect to ``/mcp/``; MCP clients POSTing to the endpoint do not
    follow redirects, so the no-slash form is routed here without one.
    """

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        scope = {**scope, "root_path": "/mcp", "path": "/mcp/", "raw_path": b"/mcp/"}
        await self._app(scope, receive, send)


def default_ui_dist(package_dir: Path | None = None) -> Path | None:
    """Locate the built web UI bundle, if one is present.

    The Docker image copies it next to the package; a pip install has none and
    gets the placeholder page instead.
    """
    base = package_dir if package_dir is not None else Path(__file__).resolve().parent
    candidate = base / "ui_dist"
    return candidate if (candidate / "index.html").is_file() else None


def _mount_ui(app: FastAPI, ui_dist: Path | None) -> None:
    if ui_dist is None:
        logger.info("No web UI bundle found; serving placeholder page at /")

        @app.get("/", response_class=HTMLResponse, include_in_schema=False)
        async def placeholder() -> str:
            return PLACEHOLDER_PAGE

        return

    from fastapi import HTTPException
    from fastapi.responses import FileResponse

    resolved_dist = ui_dist.resolve()

    # Static assets under /assets, plus an SPA fallback: client-side routes
    # (/p/<project>/note/<id>) must serve index.html on reload instead of 404.
    # Registered after all API routers, so only unmatched paths arrive here;
    # unknown API paths still answer with a JSON 404, not HTML.
    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        first_segment = full_path.split("/", 1)[0]
        if first_segment in ("v2", "proxy", "mcp"):
            raise HTTPException(status_code=404)
        candidate = (ui_dist / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(resolved_dist):
            return FileResponse(candidate)
        # Read per request: a redeployed bundle changes asset hashes, and a
        # cached index.html would point at files that no longer exist.
        return HTMLResponse((ui_dist / "index.html").read_text())


async def _maintenance_loop(app: FastAPI, config: BasicMemoryConfig) -> None:
    """Daily consolidation pass: POST /maintenance/run for every project.

    The loop must outlive individual failures — a broken pass (database
    restart, bad project state) is logged and retried at the next slot
    instead of killing the schedule until the next server restart.
    """
    import asyncio
    from datetime import datetime

    import httpx
    from httpx import ASGITransport

    from basic_memory.maintenance import seconds_until_next

    assert config.consolidation_time is not None  # caller guarantees
    while True:
        await asyncio.sleep(seconds_until_next(config.consolidation_time, datetime.now()))
        try:
            headers = {"Authorization": f"Bearer {config.auth_token}"} if config.auth_token else {}
            async with httpx.AsyncClient(
                transport=ASGITransport(app=app), base_url="http://maintenance", headers=headers
            ) as client:
                listing = await client.get("/v2/projects/")
                listing.raise_for_status()
                for project in listing.json().get("projects", []):
                    response = await client.post(
                        f"/v2/projects/{project['external_id']}/maintenance/run"
                    )
                    response.raise_for_status()
        except Exception:
            logger.exception("Scheduled maintenance pass failed; retrying at the next slot")


def create_hosted_app(config: BasicMemoryConfig, *, ui_dist: Path | None) -> FastAPI:
    """Assemble the single-process hosted app: REST API + MCP + web UI.

    Mutates and returns the shared FastAPI application from
    ``basic_memory.api.app`` — `serve` is its own process, so the shared
    instance is safe to extend, and in-process ASGI clients keep working.

    ``ui_dist`` is explicit (no ambient auto-detection): the CLI passes
    ``default_ui_dist()``, tests pass a fixture path or None for the
    placeholder.
    """
    from basic_memory.api.app import app as api_app
    from basic_memory.mcp.server import mcp as mcp_server

    if config.auth_token is not None:
        from fastmcp.server.auth.providers.jwt import StaticTokenVerifier

        # Trigger: hosted mode with BASIC_MEMORY_AUTH_TOKEN set.
        # Why: /mcp must reject unauthenticated MCP clients; the API middleware
        #      does not cover the mount (FastMCP owns its auth stack).
        # Outcome: http_app() wires RequireAuthMiddleware; tokenless requests 401.
        mcp_server.auth = StaticTokenVerifier(
            tokens={
                config.auth_token: {
                    "client_id": "hosted-owner",
                    "scopes": [],
                }
            }
        )
    else:
        # Deliberate: a tokenless (loopback) hosted app runs /mcp without auth
        # even if a previous in-process assembly configured a verifier.
        mcp_server.auth = None

    mcp_app = mcp_server.http_app(
        path="/",
        transport="streamable-http",
        # Same protection the `mcp` command applies: DNS-rebinding defense on
        # loopback binds, usable container binds behind Docker/Railway networks.
        host_origin_protection="auto",
    )

    # Starlette Mount never runs a mounted app's lifespan, so the MCP session
    # manager would silently not start; compose both lifespans explicitly.
    original_lifespan = api_app.router.lifespan_context

    @asynccontextmanager
    async def hosted_lifespan(app_: FastAPI) -> AsyncIterator[None]:
        import asyncio

        maintenance_task: asyncio.Task[None] | None = None
        async with original_lifespan(app_):
            async with mcp_app.lifespan(mcp_app):
                # Trigger: consolidation_time configured (opt-in).
                # Why: sleep-time maintenance runs inside the one hosted process;
                #      a separate scheduler service would violate the one-process
                #      topology the Railway volume forces.
                # Outcome: a daily task posts /maintenance/run for every project.
                if config.consolidation_time is not None:
                    maintenance_task = asyncio.create_task(_maintenance_loop(api_app, config))
                    api_app.state.maintenance_task = maintenance_task
                try:
                    yield
                finally:
                    if maintenance_task is not None:
                        maintenance_task.cancel()

    api_app.router.lifespan_context = hosted_lifespan

    # Auth first (outermost): unauthenticated requests never reach routing.
    # add_middleware() refuses once the app has served a request (stack built),
    # which happens under pytest where one process reuses the shared app — so
    # insert into user_middleware directly and drop the built stack; Starlette
    # rebuilds it lazily with the new middleware included.
    if config.auth_token is not None:
        from starlette.middleware import Middleware

        api_app.user_middleware.insert(
            0, Middleware(BearerAuthMiddleware, auth_token=config.auth_token)
        )
        api_app.middleware_stack = None

    api_app.router.routes.append(
        Route(
            "/mcp",
            endpoint=_ExactMcpPath(mcp_app),
            methods=["GET", "POST", "DELETE"],
            include_in_schema=False,
        )
    )
    api_app.router.routes.append(Mount("/mcp", app=mcp_app))

    _mount_ui(api_app, ui_dist)
    return api_app

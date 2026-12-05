"""Hosted `serve` seam tests: the composed app over in-process HTTP.

Covers the walking skeleton (tasks/todo.md Task 2): the placeholder page at /,
the REST API at /v2, and a real MCP streamable-HTTP handshake at /mcp with the
composed API+MCP lifespan running — the same seam the auth tasks (3-5) extend.
"""

from collections.abc import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from basic_memory.api.hosted import create_hosted_app

MCP_HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
}


@pytest.fixture
def hosted_app(app: FastAPI, app_config) -> Generator[FastAPI, None, None]:
    """Extend the shared API app with the hosted mounts, restoring it afterwards.

    create_hosted_app mutates the module-level FastAPI instance (mounts, wrapped
    lifespan, auth middleware); one pytest process reuses that instance across
    tests, so the mutation must not leak.
    """
    routes_before = list(app.router.routes)
    lifespan_before = app.router.lifespan_context
    middleware_before = list(app.user_middleware)
    stack_before = app.middleware_stack
    hosted = create_hosted_app(app_config, ui_dist=None)
    try:
        yield hosted
    finally:
        app.router.routes[:] = routes_before
        app.router.lifespan_context = lifespan_before
        app.user_middleware[:] = middleware_before
        app.middleware_stack = stack_before


@pytest_asyncio.fixture
async def hosted_client(hosted_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(
        transport=ASGITransport(app=hosted_app), base_url="http://hosted"
    ) as client:
        yield client


@pytest.mark.asyncio
async def test_root_serves_placeholder(hosted_client: AsyncClient):
    response = await hosted_client.get("/")
    assert response.status_code == 200
    assert "UI not built" in response.text


@pytest.mark.asyncio
async def test_v2_api_served_by_hosted_app(hosted_client: AsyncClient):
    response = await hosted_client.get("/v2/projects/")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_v2_requires_token_in_hosted_mode(app: FastAPI, app_config):
    """With BASIC_MEMORY_AUTH_TOKEN set, /v2 rejects missing/wrong tokens."""
    token_config = app_config.model_copy(update={"auth_token": "seam-secret"})
    routes_before = list(app.router.routes)
    lifespan_before = app.router.lifespan_context
    middleware_before = list(app.user_middleware)
    stack_before = app.middleware_stack
    try:
        hosted = create_hosted_app(token_config, ui_dist=None)
        async with AsyncClient(
            transport=ASGITransport(app=hosted), base_url="http://hosted"
        ) as client:
            assert (await client.get("/v2/projects/")).status_code == 401
            wrong = await client.get(
                "/v2/projects/", headers={"Authorization": "Bearer wrong"}
            )
            assert wrong.status_code == 401
            ok = await client.get(
                "/v2/projects/", headers={"Authorization": "Bearer seam-secret"}
            )
            assert ok.status_code == 200
            # Placeholder page stays open so the login screen can load.
            assert (await client.get("/")).status_code == 200
    finally:
        app.router.routes[:] = routes_before
        app.router.lifespan_context = lifespan_before
        app.user_middleware[:] = middleware_before
        app.middleware_stack = stack_before


@pytest.mark.asyncio
async def test_mcp_handshake_through_composed_lifespan(hosted_app: FastAPI):
    """A real MCP initialize + tools/list over /mcp proves the lifespan composition.

    Without the composed lifespan the FastMCP session manager never starts and
    the handshake fails — this is the riskiest part of the hosted assembly.
    """
    async with hosted_app.router.lifespan_context(hosted_app):
        async with AsyncClient(
            transport=ASGITransport(app=hosted_app), base_url="http://hosted"
        ) as client:
            # No trailing slash on purpose: the exact-path shim must avoid the
            # 307 Starlette would otherwise answer, which MCP clients don't follow.
            init_response = await client.post(
                "/mcp",
                headers=MCP_HEADERS,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-06-18",
                        "capabilities": {},
                        "clientInfo": {"name": "hosted-seam-test", "version": "0"},
                    },
                },
            )
            assert init_response.status_code == 200, init_response.text
            session_id = init_response.headers.get("mcp-session-id")
            assert session_id, "streamable-http must return a session id"
            assert '"serverInfo"' in init_response.text

            session_headers = {**MCP_HEADERS, "mcp-session-id": session_id}
            initialized_response = await client.post(
                "/mcp",
                headers=session_headers,
                json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            )
            assert initialized_response.status_code in (200, 202), initialized_response.text

            tools_response = await client.post(
                "/mcp",
                headers=session_headers,
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            )
            assert tools_response.status_code == 200, tools_response.text
            assert '"bm_' in tools_response.text, "expected Basic Memory tools in tools/list"

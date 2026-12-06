"""Hosted `serve` seam tests: the composed app over in-process HTTP.

Covers the walking skeleton (tasks/todo.md Task 2): the placeholder page at /,
the REST API at /v2, and a real MCP streamable-HTTP handshake at /mcp with the
composed API+MCP lifespan running — the same seam the auth tasks (3-5) extend.
"""

import contextlib
from collections.abc import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from basic_memory.api.hosted import create_hosted_app
from basic_memory.config_models import BasicMemoryConfig
import basic_memory.mcp.server as mcp_server_module

MCP_HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
}


@contextlib.contextmanager
def _hosted(app: FastAPI, config: BasicMemoryConfig):
    """Run create_hosted_app and undo every mutation of the shared globals.

    The hosted assembly mutates the module-level FastAPI instance (mounts,
    wrapped lifespan, auth middleware) and, in token mode, the module-level
    FastMCP instance's auth provider; one pytest process reuses both across
    tests, so nothing may leak.
    """
    routes_before = list(app.router.routes)
    lifespan_before = app.router.lifespan_context
    middleware_before = list(app.user_middleware)
    stack_before = app.middleware_stack
    mcp_auth_before = mcp_server_module.mcp.auth
    try:
        yield create_hosted_app(config, ui_dist=None)
    finally:
        app.router.routes[:] = routes_before
        app.router.lifespan_context = lifespan_before
        app.user_middleware[:] = middleware_before
        app.middleware_stack = stack_before
        mcp_server_module.mcp.auth = mcp_auth_before


@pytest.fixture
def hosted_app(app: FastAPI, app_config) -> Generator[FastAPI, None, None]:
    with _hosted(app, app_config) as hosted:
        yield hosted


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


async def _mcp_initialize(client: AsyncClient, token: str | None = None):
    headers = dict(MCP_HEADERS)
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    return await client.post(
        "/mcp",
        headers=headers,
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


@pytest.mark.asyncio
async def test_v2_requires_token_in_hosted_mode(app: FastAPI, app_config):
    """With BASIC_MEMORY_AUTH_TOKEN set, /v2 rejects missing/wrong tokens."""
    token_config = app_config.model_copy(update={"auth_token": "seam-secret"})
    with _hosted(app, token_config) as hosted:
        async with AsyncClient(
            transport=ASGITransport(app=hosted), base_url="http://hosted"
        ) as client:
            assert (await client.get("/v2/projects/")).status_code == 401
            wrong = await client.get("/v2/projects/", headers={"Authorization": "Bearer wrong"})
            assert wrong.status_code == 401
            ok = await client.get("/v2/projects/", headers={"Authorization": "Bearer seam-secret"})
            assert ok.status_code == 200
            # Placeholder page stays open so the login screen can load.
            assert (await client.get("/")).status_code == 200
            # The API schema surface is guarded too.
            assert (await client.get("/openapi.json")).status_code == 401


@pytest.mark.asyncio
async def test_mcp_rejects_missing_and_wrong_token(app: FastAPI, app_config):
    """With a token configured, /mcp rejects unauthenticated MCP requests."""
    token_config = app_config.model_copy(update={"auth_token": "seam-secret"})
    with _hosted(app, token_config) as hosted:
        async with AsyncClient(
            transport=ASGITransport(app=hosted), base_url="http://hosted"
        ) as client:
            assert (await _mcp_initialize(client)).status_code == 401
            assert (await _mcp_initialize(client, token="wrong")).status_code == 401


@pytest.mark.asyncio
async def test_mcp_handshake_with_token_in_hosted_mode(app: FastAPI, app_config):
    """The full hosted mode: MCP handshake succeeds with the configured token."""
    token_config = app_config.model_copy(update={"auth_token": "seam-secret"})
    with _hosted(app, token_config) as hosted:
        async with hosted.router.lifespan_context(hosted):
            async with AsyncClient(
                transport=ASGITransport(app=hosted), base_url="http://hosted"
            ) as client:
                init_response = await _mcp_initialize(client, token="seam-secret")
                assert init_response.status_code == 200, init_response.text
                assert '"serverInfo"' in init_response.text


@pytest.mark.asyncio
async def test_hosted_mode_tool_call_end_to_end(app: FastAPI, app_config, monkeypatch):
    """Full hosted mode: external MCP client with token calls a real tool.

    The tool call crosses both auth layers: the FastMCP verifier on /mcp and,
    inside the process, the bearer middleware on /v2 — the in-process ASGI
    client must inject the configured token for the hop to succeed.
    """
    import basic_memory.config as config_module
    from basic_memory.config import ConfigManager

    monkeypatch.setenv("BASIC_MEMORY_AUTH_TOKEN", "seam-secret")
    monkeypatch.setattr(config_module, "_CONFIG_CACHE", None)
    monkeypatch.setattr(config_module, "_CONFIG_MTIME", None)
    monkeypatch.setattr(config_module, "_CONFIG_SIZE", None)

    with _hosted(app, ConfigManager().config) as hosted:
        async with hosted.router.lifespan_context(hosted):
            async with AsyncClient(
                transport=ASGITransport(app=hosted), base_url="http://hosted"
            ) as client:
                init_response = await _mcp_initialize(client, token="seam-secret")
                assert init_response.status_code == 200, init_response.text
                session_headers = {
                    **MCP_HEADERS,
                    "Authorization": "Bearer seam-secret",
                    "mcp-session-id": init_response.headers["mcp-session-id"],
                }
                await client.post(
                    "/mcp",
                    headers=session_headers,
                    json={"jsonrpc": "2.0", "method": "notifications/initialized"},
                )
                call_response = await client.post(
                    "/mcp",
                    headers=session_headers,
                    json={
                        "jsonrpc": "2.0",
                        "id": 3,
                        "method": "tools/call",
                        "params": {"name": "bm_project_list", "arguments": {}},
                    },
                )
                assert call_response.status_code == 200, call_response.text
                assert '"isError":true' not in call_response.text.replace(" ", "")
                assert "401" not in call_response.text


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
            init_response = await _mcp_initialize(client)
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


@pytest.mark.asyncio
async def test_write_provenance_stamped_from_actor_headers(app: FastAPI, app_config):
    """Task 27: actor headers land in note frontmatter as created_by/updated_by."""
    with _hosted(app, app_config) as hosted:
        async with AsyncClient(
            transport=ASGITransport(app=hosted), base_url="http://hosted"
        ) as client:
            projects = (await client.get("/v2/projects/")).json()
            ext = projects["projects"][0]["external_id"]
            write = await client.post(
                f"/v2/projects/{ext}/knowledge/write",
                json={
                    "note": {
                        "title": "Provenance Test",
                        "directory": "/",
                        "content": "# Provenance Test\n\n- [fact] written by an agent\n",
                    },
                    "overwrite": False,
                },
                headers={
                    "X-BM-Actor-Kind": "agent",
                    "X-BM-Actor-Name": "kimi-code",
                },
            )
            assert write.status_code == 200, write.text
            entity_id = write.json()["entity"]["external_id"]
            content = (await client.get(f"/v2/projects/{ext}/resource/{entity_id}")).text
            assert "created_by: agent:kimi-code" in content
            assert "updated_by: agent:kimi-code" in content


@pytest.mark.asyncio
async def test_write_without_actor_headers_stays_unstamped(app: FastAPI, app_config):
    """CLI/background writes (no headers) keep authorship keys untouched."""
    with _hosted(app, app_config) as hosted:
        async with AsyncClient(
            transport=ASGITransport(app=hosted), base_url="http://hosted"
        ) as client:
            projects = (await client.get("/v2/projects/")).json()
            ext = projects["projects"][0]["external_id"]
            write = await client.post(
                f"/v2/projects/{ext}/knowledge/write",
                json={
                    "note": {
                        "title": "No Provenance",
                        "directory": "/",
                        "content": "# No Provenance\n",
                    },
                    "overwrite": False,
                },
            )
            assert write.status_code == 200, write.text
            entity_id = write.json()["entity"]["external_id"]
            content = (await client.get(f"/v2/projects/{ext}/resource/{entity_id}")).text
            assert "created_by" not in content


@pytest.mark.asyncio
async def test_mcp_tool_write_stamps_agent_provenance(app: FastAPI, app_config, monkeypatch):
    """Full chain: MCP client name -> actor headers -> frontmatter authorship."""
    import basic_memory.config as config_module
    from basic_memory.config import ConfigManager

    monkeypatch.setenv("BASIC_MEMORY_AUTH_TOKEN", "seam-secret")
    monkeypatch.setattr(config_module, "_CONFIG_CACHE", None)
    monkeypatch.setattr(config_module, "_CONFIG_MTIME", None)
    monkeypatch.setattr(config_module, "_CONFIG_SIZE", None)

    with _hosted(app, ConfigManager().config) as hosted:
        async with hosted.router.lifespan_context(hosted):
            async with AsyncClient(
                transport=ASGITransport(app=hosted), base_url="http://hosted"
            ) as client:
                init_response = await _mcp_initialize(client, token="seam-secret")
                assert init_response.status_code == 200, init_response.text
                session_headers = {
                    **MCP_HEADERS,
                    "Authorization": "Bearer seam-secret",
                    "mcp-session-id": init_response.headers["mcp-session-id"],
                }
                await client.post(
                    "/mcp",
                    headers=session_headers,
                    json={"jsonrpc": "2.0", "method": "notifications/initialized"},
                )
                call_response = await client.post(
                    "/mcp",
                    headers=session_headers,
                    json={
                        "jsonrpc": "2.0",
                        "id": 4,
                        "method": "tools/call",
                        "params": {
                            "name": "bm_write",
                            "arguments": {
                                "project": "test-project",
                                "title": "MCP Provenance Note",
                                "directory": "/",
                                "content": "# MCP Provenance Note\n\n- [fact] via tool call\n",
                            },
                        },
                    },
                )
                assert call_response.status_code == 200, call_response.text
                assert '"isError":true' not in call_response.text.replace(" ", "")

                projects = (
                    await client.get(
                        "/v2/projects/", headers={"Authorization": "Bearer seam-secret"}
                    )
                ).json()
                ext = projects["projects"][0]["external_id"]
                listing = (
                    await client.get(
                        f"/v2/projects/{ext}/directory/list",
                        params={"dir_name": "/", "depth": 1},
                        headers={"Authorization": "Bearer seam-secret"},
                    )
                ).json()
                note = next(n for n in listing["nodes"] if n.get("title") == "MCP Provenance Note")
                content = (
                    await client.get(
                        f"/v2/projects/{ext}/resource/{note['external_id']}",
                        headers={"Authorization": "Bearer seam-secret"},
                    )
                ).text
                assert "created_by: agent:hosted-seam-test" in content


@pytest.mark.asyncio
async def test_review_queue_lists_agent_notes_until_human_touch(app: FastAPI, app_config):
    """Task 28: agent-written notes queue for review; a human write clears them."""
    with _hosted(app, app_config) as hosted:
        async with AsyncClient(
            transport=ASGITransport(app=hosted), base_url="http://hosted"
        ) as client:
            projects = (await client.get("/v2/projects/")).json()
            ext = projects["projects"][0]["external_id"]

            write = await client.post(
                f"/v2/projects/{ext}/knowledge/write",
                json={
                    "note": {
                        "title": "Agent Draft Finding",
                        "directory": "/",
                        "content": "# Agent Draft Finding\n\n- [fact] inferred by an agent\n",
                    },
                    "overwrite": False,
                },
                headers={"X-BM-Actor-Kind": "agent", "X-BM-Actor-Name": "kimi-code"},
            )
            assert write.status_code == 200, write.text
            entity_id = write.json()["entity"]["external_id"]

            queue = await client.get(f"/v2/projects/{ext}/review/queue")
            assert queue.status_code == 200, queue.text
            items = queue.json()["items"]
            assert any(item["external_id"] == entity_id for item in items)
            queued = next(i for i in items if i["external_id"] == entity_id)
            assert queued["title"] == "Agent Draft Finding"

            # Human review: rewrite with human provenance (what the UI does).
            content = (await client.get(f"/v2/projects/{ext}/resource/{entity_id}")).text
            review = await client.post(
                f"/v2/projects/{ext}/knowledge/write",
                json={
                    "note": {
                        "title": "Agent Draft Finding",
                        "directory": "/",
                        "file_name": "Agent Draft Finding.md",
                        "content": content,
                    },
                    "overwrite": True,
                },
                headers={"X-BM-Actor-Kind": "human", "X-BM-Actor-Name": "web-ui"},
            )
            assert review.status_code == 200, review.text

            queue_after = await client.get(f"/v2/projects/{ext}/review/queue")
            assert all(item["external_id"] != entity_id for item in queue_after.json()["items"])


@pytest.mark.asyncio
async def test_maintenance_report_and_run(app: FastAPI, app_config, test_project):
    """Task 30: report finds seeded issues; run writes the maintenance note."""
    with _hosted(app, app_config) as hosted:
        async with AsyncClient(
            transport=ASGITransport(app=hosted), base_url="http://hosted"
        ) as client:
            ext = test_project.external_id
            # Seed: duplicate titles + a broken wikilink.
            for directory in ("a", "b"):
                await client.post(
                    f"/v2/projects/{ext}/knowledge/write",
                    json={
                        "note": {
                            "title": "Duplicate Plan",
                            "directory": directory,
                            "content": "# Duplicate Plan\n\nSee [[Missing Target]]\n",
                        },
                        "overwrite": False,
                    },
                )

            report = await client.get(f"/v2/projects/{ext}/maintenance/report")
            assert report.status_code == 200, report.text
            payload = report.json()
            assert "Duplicate Plan" in payload["duplicate_titles"]
            assert any("Missing Target" in link for link in payload["broken_links"])
            assert payload["is_clean"] is False

            run = await client.post(f"/v2/projects/{ext}/maintenance/run")
            assert run.status_code == 200, run.text
            note_path = run.json()["note_file_path"]
            assert note_path.startswith("maintenance/")

            # The report note is retrievable and stamped agent:maintenance.
            listing = (
                await client.get(
                    f"/v2/projects/{ext}/directory/list",
                    params={"dir_name": "/maintenance", "depth": 1},
                )
            ).json()
            note = next(n for n in listing["nodes"] if n.get("type") == "file")
            content = (await client.get(f"/v2/projects/{ext}/resource/{note['external_id']}")).text
            assert "Duplicate Plan" in content
            assert "created_by: agent:maintenance" in content


@pytest.mark.asyncio
async def test_maintenance_scheduler_registered_only_when_configured(app: FastAPI, app_config):
    """The daily task exists iff consolidation_time is set, and cancels on shutdown."""
    scheduled_config = app_config.model_copy(update={"consolidation_time": "04:00"})
    with _hosted(app, scheduled_config) as hosted:
        async with hosted.router.lifespan_context(hosted):
            task = getattr(app.state, "maintenance_task", None)
            assert task is not None and not task.done()
        assert task.cancelled() or task.cancelling()

    with _hosted(app, app_config) as hosted:
        app.state.maintenance_task = None
        async with hosted.router.lifespan_context(hosted):
            assert getattr(app.state, "maintenance_task", None) is None

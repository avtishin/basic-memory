"""Unit tests for the hosted `serve` assembly (fail-closed rule, placeholder)."""

import pytest

from basic_memory.api.hosted import (
    HostedAuthRequiredError,
    PLACEHOLDER_PAGE,
    require_auth_for_public_bind,
)


class TestRequireAuthForPublicBind:
    """The fail-closed startup rule for the hosted server."""

    def test_public_bind_without_token_refuses_to_start(self):
        """0.0.0.0 without a token must fail closed, not warn and proceed."""
        with pytest.raises(HostedAuthRequiredError, match="BASIC_MEMORY_AUTH_TOKEN"):
            require_auth_for_public_bind("0.0.0.0", None)

    def test_public_bind_with_token_starts(self):
        require_auth_for_public_bind("0.0.0.0", "secret-token")

    def test_loopback_without_token_starts(self):
        """Local development stays auth-free on loopback binds."""
        require_auth_for_public_bind("127.0.0.1", None)

    def test_localhost_without_token_starts(self):
        require_auth_for_public_bind("localhost", None)

    def test_non_loopback_hostname_without_token_refuses(self):
        """Hostnames other than localhost are treated as exposed."""
        with pytest.raises(HostedAuthRequiredError):
            require_auth_for_public_bind("my-host.example.com", None)


class TestPlaceholderPage:
    def test_placeholder_names_the_missing_bundle(self):
        assert "UI not built" in PLACEHOLDER_PAGE


class TestBearerAuthMiddleware:
    """Token gate for the hosted API surface (/v2, /proxy)."""

    def _app(self, token: str | None):
        from fastapi import FastAPI
        from fastapi.responses import PlainTextResponse

        from basic_memory.api.hosted import BearerAuthMiddleware

        app = FastAPI()
        app.add_middleware(BearerAuthMiddleware, auth_token=token)

        @app.get("/v2/projects/")
        async def v2():
            return PlainTextResponse("projects")

        @app.get("/proxy/projects/projects")
        async def proxy():
            return PlainTextResponse("proxy")

        @app.get("/other")
        async def other():
            return PlainTextResponse("open")

        return app

    def _client(self, token: str | None):
        from starlette.testclient import TestClient

        return TestClient(self._app(token))

    def test_missing_header_rejected(self):
        response = self._client("secret").get("/v2/projects/")
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"

    def test_wrong_token_rejected(self):
        response = self._client("secret").get(
            "/v2/projects/", headers={"Authorization": "Bearer wrong"}
        )
        assert response.status_code == 401

    def test_correct_token_accepted(self):
        response = self._client("secret").get(
            "/v2/projects/", headers={"Authorization": "Bearer secret"}
        )
        assert response.status_code == 200

    def test_proxy_prefix_guarded(self):
        assert self._client("secret").get("/proxy/projects/projects").status_code == 401

    def test_non_api_paths_exempt(self):
        """Static UI, login, and the MCP mount manage their own auth."""
        assert self._client("secret").get("/other").status_code == 200

    def test_no_token_configured_passes_through(self):
        """Loopback mode without a token keeps the API open for local use."""
        assert self._client(None).get("/v2/projects/").status_code == 200

    def test_non_bearer_scheme_rejected(self):
        response = self._client("secret").get(
            "/v2/projects/", headers={"Authorization": "Basic c2VjcmV0"}
        )
        assert response.status_code == 401

    def test_docs_and_openapi_guarded(self):
        """The API schema surface is part of the guarded hosted surface."""
        from fastapi import FastAPI
        from starlette.testclient import TestClient

        from basic_memory.api.hosted import BearerAuthMiddleware

        app = FastAPI()
        app.add_middleware(BearerAuthMiddleware, auth_token="secret")

        @app.get("/v2/ping")
        async def ping():
            return {"ok": True}

        client = TestClient(app)
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(path).status_code == 401, path
            ok = client.get(path, headers={"Authorization": "Bearer secret"})
            assert ok.status_code == 200, path


class TestUiMount:
    def test_default_ui_dist_none_without_bundle(self, tmp_path):
        from basic_memory.api.hosted import default_ui_dist

        assert default_ui_dist(tmp_path) is None

    def test_default_ui_dist_finds_bundle(self, tmp_path):
        from basic_memory.api.hosted import default_ui_dist

        (tmp_path / "ui_dist").mkdir()
        (tmp_path / "ui_dist" / "index.html").write_text("<html>ui</html>")
        assert default_ui_dist(tmp_path) == tmp_path / "ui_dist"

    def test_mounted_bundle_serves_index(self, tmp_path):
        """With a built bundle present, / serves its index.html instead of the placeholder."""
        from fastapi import FastAPI
        from starlette.testclient import TestClient

        from basic_memory.api.hosted import _mount_ui

        (tmp_path / "index.html").write_text("<html>real ui</html>")
        app = FastAPI()
        _mount_ui(app, tmp_path)

        response = TestClient(app).get("/")
        assert response.status_code == 200
        assert "real ui" in response.text

    def test_spa_fallback_serves_index_for_deep_paths(self, tmp_path):
        """Client-side routes like /p/demo must not 404 on a page reload."""
        from fastapi import FastAPI
        from starlette.testclient import TestClient

        from basic_memory.api.hosted import _mount_ui

        (tmp_path / "index.html").write_text("<html>real ui</html>")
        app = FastAPI()
        _mount_ui(app, tmp_path)

        response = TestClient(app).get("/p/demo/note/123")
        assert response.status_code == 200
        assert "real ui" in response.text

    def test_spa_fallback_does_not_swallow_api_paths(self, tmp_path):
        """Unknown /v2 paths stay API 404s, not HTML."""
        from fastapi import FastAPI
        from starlette.testclient import TestClient

        from basic_memory.api.hosted import _mount_ui

        (tmp_path / "index.html").write_text("<html>real ui</html>")
        app = FastAPI()
        _mount_ui(app, tmp_path)

        response = TestClient(app).get("/v2/nonexistent")
        assert response.status_code == 404
        assert "real ui" not in response.text

    def test_static_asset_served_from_bundle(self, tmp_path):
        """Existing files inside the bundle are served with their content."""
        from fastapi import FastAPI
        from starlette.testclient import TestClient

        from basic_memory.api.hosted import _mount_ui

        (tmp_path / "index.html").write_text("<html>real ui</html>")
        (tmp_path / "assets").mkdir()
        (tmp_path / "assets" / "app.js").write_text("console.log('bundle')")
        app = FastAPI()
        _mount_ui(app, tmp_path)

        response = TestClient(app).get("/assets/app.js")
        assert response.status_code == 200
        assert "console.log" in response.text

    def test_traversal_outside_bundle_gets_index_not_files(self, tmp_path):
        """Paths escaping ui_dist must never serve files from the package tree."""
        from fastapi import FastAPI
        from starlette.testclient import TestClient

        from basic_memory.api.hosted import _mount_ui

        bundle = tmp_path / "ui_dist"
        bundle.mkdir()
        (bundle / "index.html").write_text("<html>real ui</html>")
        (tmp_path / "secret.txt").write_text("outside the bundle")
        app = FastAPI()
        _mount_ui(app, bundle)

        # %2e%2e survives client-side normalization and decodes to ".." server-side.
        response = TestClient(app).get("/%2e%2e/secret.txt")
        assert response.status_code == 200
        assert "outside the bundle" not in response.text
        assert "real ui" in response.text

    def test_placeholder_route_serves_without_bundle(self):
        from fastapi import FastAPI
        from starlette.testclient import TestClient

        from basic_memory.api.hosted import _mount_ui

        app = FastAPI()
        _mount_ui(app, None)

        response = TestClient(app).get("/")
        assert response.status_code == 200
        assert "UI not built" in response.text

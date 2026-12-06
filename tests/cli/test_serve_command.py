"""Tests for the `basic-memory serve` command's fail-closed startup rule.

The hosted surface exposes every MCP tool and API route, so a public bind
without BASIC_MEMORY_AUTH_TOKEN must exit instead of serving. Loopback binds
without a token stay allowed for local use.
"""

from typing import Any

import pytest
from typer.testing import CliRunner

import basic_memory.config as config_module
from basic_memory.cli.main import app as cli_app

runner = CliRunner()


@pytest.fixture
def isolated_config(monkeypatch, tmp_path):
    """Point ConfigManager at an empty config dir and reset its cache."""
    monkeypatch.setenv("BASIC_MEMORY_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.delenv("BASIC_MEMORY_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(config_module, "_CONFIG_CACHE", None)
    monkeypatch.setattr(config_module, "_CONFIG_MTIME", None)
    monkeypatch.setattr(config_module, "_CONFIG_SIZE", None)
    return tmp_path


@pytest.fixture
def captured_run(monkeypatch) -> dict[str, Any]:
    """Stub the hosted assembly and uvicorn so the command returns immediately."""
    captured: dict[str, Any] = {}

    import basic_memory.api.hosted as hosted_module

    sentinel_app = object()
    monkeypatch.setattr(hosted_module, "create_hosted_app", lambda config, **kwargs: sentinel_app)

    import uvicorn

    def record_run(app: Any, **kwargs: Any) -> None:
        captured["app"] = app
        captured.update(kwargs)

    monkeypatch.setattr(uvicorn, "run", record_run)
    captured["sentinel_app"] = sentinel_app
    return captured


def test_public_bind_without_token_exits(isolated_config):
    result = runner.invoke(cli_app, ["serve", "--host", "0.0.0.0"])

    assert result.exit_code == 2
    assert "BASIC_MEMORY_AUTH_TOKEN" in result.output


def test_loopback_without_token_starts(isolated_config, captured_run):
    result = runner.invoke(cli_app, ["serve", "--port", "8123"])

    assert result.exit_code == 0, result.output
    assert captured_run["app"] is captured_run["sentinel_app"]
    assert captured_run["host"] == "127.0.0.1"
    assert captured_run["port"] == 8123


def test_public_bind_with_token_starts(isolated_config, captured_run, monkeypatch):
    monkeypatch.setenv("BASIC_MEMORY_AUTH_TOKEN", "cli-secret")
    monkeypatch.setattr(config_module, "_CONFIG_CACHE", None)

    result = runner.invoke(cli_app, ["serve", "--host", "0.0.0.0"])

    assert result.exit_code == 0, result.output
    assert captured_run["host"] == "0.0.0.0"

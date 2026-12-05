"""Hosted mode: the in-process ASGI client authenticates with the configured token.

The hosted app guards /v2 and /proxy with bearer auth. MCP tools reach the API
through this client inside the same process, so it must present the configured
token itself — no middleware exemptions, nothing spoofable from the network.
"""

import httpx
from fastapi import FastAPI

import basic_memory.config as config_module
from basic_memory.mcp.async_client import _build_asgi_client


def _reset_config_cache(monkeypatch):
    monkeypatch.setattr(config_module, "_CONFIG_CACHE", None)
    monkeypatch.setattr(config_module, "_CONFIG_MTIME", None)
    monkeypatch.setattr(config_module, "_CONFIG_SIZE", None)


def test_asgi_client_injects_configured_auth_token(monkeypatch):
    _reset_config_cache(monkeypatch)
    monkeypatch.setenv("BASIC_MEMORY_AUTH_TOKEN", "hop-secret")

    client = _build_asgi_client(FastAPI(), httpx.Timeout(30.0))

    assert client.headers["Authorization"] == "Bearer hop-secret"


def test_asgi_client_sends_no_auth_header_without_token(monkeypatch):
    _reset_config_cache(monkeypatch)
    monkeypatch.delenv("BASIC_MEMORY_AUTH_TOKEN", raising=False)

    client = _build_asgi_client(FastAPI(), httpx.Timeout(30.0))

    assert "authorization" not in client.headers

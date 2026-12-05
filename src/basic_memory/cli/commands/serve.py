"""Hosted server command: REST API, MCP endpoint, and web UI in one process."""

import os

import typer
from loguru import logger

from basic_memory.cli.app import app
from basic_memory.config import ConfigManager


@app.command()
def serve(
    host: str = typer.Option(
        "127.0.0.1",
        help=(
            "Host to bind. Non-loopback binds require BASIC_MEMORY_AUTH_TOKEN; "
            "startup refuses to serve a public bind without it."
        ),
    ),
    port: int = typer.Option(8000, help="Port to bind"),
):  # pragma: no cover - thin entry; behavior covered via hosted module + integration tests
    """Run the hosted server: REST API (/v2), MCP endpoint (/mcp), and web UI (/).

    One process serves everything, so a hosted deployment (e.g. Railway) stays a
    single service with a single data volume. Unlike `mcp --transport
    streamable-http`, this command fails closed: a non-loopback bind without
    BASIC_MEMORY_AUTH_TOKEN exits instead of warning.
    """
    # --- Routing setup ---
    # Trigger: hosted server startup.
    # Why: like the mcp HTTP transports, the hosted surface is a local API
    #      endpoint and must never route through cloud.
    # Outcome: explicit local override for the whole process.
    os.environ["BASIC_MEMORY_FORCE_LOCAL"] = "true"
    os.environ.pop("BASIC_MEMORY_FORCE_CLOUD", None)
    os.environ["BASIC_MEMORY_EXPLICIT_ROUTING"] = "true"

    config = ConfigManager().config

    from basic_memory.api.hosted import (
        HostedAuthRequiredError,
        create_hosted_app,
        require_auth_for_public_bind,
    )

    try:
        require_auth_for_public_bind(host, config.auth_token)
    except HostedAuthRequiredError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(2)

    # uvloop must own the loop policy before uvicorn creates the loop; see the
    # matching note in the mcp command (#831/#877). No-op for SQLite.
    from basic_memory.db import maybe_install_uvloop

    maybe_install_uvloop(config)

    hosted_app = create_hosted_app(config)

    import uvicorn

    logger.info(
        f"Starting hosted server on {host}:{port} (auth={'on' if config.auth_token else 'off'})"
    )
    uvicorn.run(hosted_app, host=host, port=port, log_level="info")

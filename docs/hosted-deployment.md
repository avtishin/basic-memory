# Hosted Deployment (Railway and other container hosts)

`basic-memory serve` runs the whole product in one process: the REST API
(`/v2`, `/proxy`), the MCP endpoint (`/mcp`, streamable HTTP), and the web UI
(`/`). One process means one Railway service and one volume holding the SQLite
index, the markdown files, and the config.

## Authentication (required for public binds)

The hosted surface has real authentication: one static bearer token.

```bash
# generate a token, e.g.
openssl rand -hex 32
```

Set it as `BASIC_MEMORY_AUTH_TOKEN` in the service variables. Behavior:

- **Public bind without a token: the server refuses to start** (exit code 2,
  error names the variable). There is no insecure opt-out.
- Loopback binds (`127.0.0.1`, `localhost`) may run without a token for local
  use.
- `bm config get auth_token` and `bm config list` always show the token
  masked; it is never logged.

> **Migrating a tokenless deployment:** earlier revisions of `railway.toml`
> started `basic-memory mcp --transport streamable-http`, which has no
> authentication and only warns on public binds. After upgrading to the
> `serve` start command, the service will not start until
> `BASIC_MEMORY_AUTH_TOKEN` is set. Set the variable first, then redeploy.

## Railway setup

1. Attach a **Volume** mounted at `/app/data` — it holds the SQLite index,
   config (`BASIC_MEMORY_HOME=/app/data/basic-memory`) and the markdown
   knowledge files (`BASIC_MEMORY_PROJECT_ROOT=/app/data`).
2. Set variables:
   - `BASIC_MEMORY_AUTH_TOKEN` — required (see above)
   - `BASIC_MEMORY_DEFAULT_PROJECT=main`
   - `BASIC_MEMORY_SYNC_CHANGES=true`
   - `BASIC_MEMORY_LOG_LEVEL=INFO`
3. Deploy. The start command is
   `basic-memory serve --host 0.0.0.0 --port ${PORT}` (see `railway.toml`).
4. Attach a public domain when ready — the instance is safe to expose once the
   token is set. Alternatively keep the service on Railway **private
   networking** only; the token is still required, and clients connect over
   the private network with the same Authorization header.

## Connecting MCP clients

Per-agent setup (Claude Code, Kimi Code, Codex, Cursor, generic) plus the
optional "memory protocol" snippet that makes agents search and save
proactively: **[connecting-agents.md](connecting-agents.md)**.

Streamable-HTTP MCP clients send the token as a static header:

```json
{
  "mcpServers": {
    "basic-memory": {
      "url": "https://your-service.up.railway.app/mcp",
      "headers": {
        "Authorization": "Bearer <BASIC_MEMORY_AUTH_TOKEN>"
      }
    }
  }
}
```

Claude Code:

```bash
claude mcp add --transport http basic-memory \
  https://your-service.up.railway.app/mcp \
  --header "Authorization: Bearer <BASIC_MEMORY_AUTH_TOKEN>"
```

## Web UI

Open `https://your-service.up.railway.app/` and sign in with the same token.
The Docker image ships the built UI; a plain `pip install basic-memory`
serves a placeholder page instead (API and `/mcp` are unaffected). Build the
UI locally with `just ui-build`.

## Local use

`basic-memory serve` on the default loopback bind works without a token —
useful for trying the UI against a local knowledge base:

```bash
basic-memory serve            # http://127.0.0.1:8000
```

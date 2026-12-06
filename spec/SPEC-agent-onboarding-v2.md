# Spec Delta: agent-onboarding V2 — remaining hosts and session hooks

Status: proposed
Module of: spec/capability-map.md (V2). V1 shipped in PR #1: `install remote`
(claude-code, kimi-code), memory protocol, docs/connecting-agents.md.

## Objective

Close the remaining gaps so every major agent host can be wired to a hosted
instance with one command, and make proactive memory use guaranteed rather
than model-dependent where the host supports session hooks.

## Current Behavior

- `basic-memory install remote --agent claude-code|kimi-code` writes MCP
  config, installs memory-* skills, adds the memory protocol.
- Proactivity relies on global instructions / a protocol skill — the model
  can still under-use memory in long sessions.
- Codex CLI, Cursor and other hosts are manual (docs recipes only).

## New Behavior

1. **`install remote --agent codex`**: merge `[mcp_servers.basic-memory]`
   (url + bearer token via env var reference where supported) into
   `~/.codex/config.toml` without disturbing existing entries; append the
   marked protocol block to `~/.codex/AGENTS.md`; copy memory-* skills to the
   host's skill directory if one exists (otherwise skip with a note).
2. **Session hooks (opt-in `--hooks`)**: for hosts with documented session
   hooks (claude-code, kimi-code), install a SessionStart hook that injects a
   one-line reminder to consult Basic Memory (`bm_search`/`bm_recent`) at the
   start of every session. Hook config is idempotent and clearly marked;
   `--no-hooks` / absence keeps today's behavior.
3. **`install remote --status`**: report per host whether MCP config, skills,
   and protocol are present and where they point (read-only).

## Success Criteria

1. `install remote --agent codex --url ... --token ...` produces a working
   Codex MCP entry; re-running is idempotent; existing config.toml entries
   survive.
2. With `--hooks`, a new Claude Code / Kimi Code session shows the memory
   reminder without any user prompt; removing the flag never leaves a stale
   hook behind (documented uninstall note).
3. `--status` output matches reality for each supported host.
4. Unit tests for the TOML merge and hook upsert; dry-run covers all hosts.

## Boundaries

- Ask first: new dependencies (TOML writing — prefer a minimal hand-rolled
  writer or tomllib+regeneration over a new dependency; decide in plan).
- Never: edit files outside the host's documented config locations; store the
  token in world-readable files where the host supports env indirection.

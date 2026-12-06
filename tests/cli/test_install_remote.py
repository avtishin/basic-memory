"""Tests for `basic-memory install remote` (connect an agent host to a hosted instance)."""

import json


from basic_memory.cli.commands.install_remote import (
    PROTOCOL_END,
    PROTOCOL_START,
    kimi_mcp_entry,
    merge_kimi_mcp_config,
    upsert_marked_block,
)


class TestUpsertMarkedBlock:
    def test_appends_to_empty_file(self):
        result = upsert_marked_block("", "BODY")
        assert PROTOCOL_START in result
        assert "BODY" in result
        assert PROTOCOL_END in result

    def test_appends_after_existing_content(self):
        result = upsert_marked_block("# My instructions\n\nKeep me.\n", "BODY")
        assert result.startswith("# My instructions")
        assert "Keep me." in result
        assert "BODY" in result

    def test_replaces_existing_block_idempotently(self):
        once = upsert_marked_block("# Head\n", "OLD BODY")
        twice = upsert_marked_block(once, "NEW BODY")
        assert "OLD BODY" not in twice
        assert "NEW BODY" in twice
        assert twice.count(PROTOCOL_START) == 1
        # Everything outside the markers survives.
        assert twice.startswith("# Head")

    def test_same_body_is_stable(self):
        once = upsert_marked_block("base\n", "BODY")
        assert upsert_marked_block(once, "BODY") == once


class TestMergeKimiMcpConfig:
    def test_creates_entry_in_empty_config(self):
        merged = merge_kimi_mcp_config({}, "https://memory.example.com/mcp", token=None)
        entry = merged["mcpServers"]["basic-memory"]
        assert entry["url"] == "https://memory.example.com/mcp"
        # Without a literal token the config references an env var instead of
        # writing a secret to disk.
        assert entry["bearerTokenEnvVar"] == "BASIC_MEMORY_AUTH_TOKEN"
        assert "headers" not in entry

    def test_literal_token_uses_headers(self):
        merged = merge_kimi_mcp_config({}, "https://x/mcp", token="sekret")
        entry = merged["mcpServers"]["basic-memory"]
        assert entry["headers"] == {"Authorization": "Bearer sekret"}
        assert "bearerTokenEnvVar" not in entry

    def test_preserves_other_servers(self):
        existing = {"mcpServers": {"linear": {"url": "https://mcp.linear.app/mcp"}}}
        merged = merge_kimi_mcp_config(existing, "https://x/mcp", token=None)
        assert merged["mcpServers"]["linear"]["url"] == "https://mcp.linear.app/mcp"
        assert "basic-memory" in merged["mcpServers"]

    def test_reinstall_is_idempotent(self):
        once = merge_kimi_mcp_config({}, "https://x/mcp", token=None)
        twice = merge_kimi_mcp_config(once, "https://x/mcp", token=None)
        assert twice == once

    def test_kimi_entry_shape(self):
        assert kimi_mcp_entry("https://x/mcp", None)["url"] == "https://x/mcp"


class TestInstallRemoteCommand:
    def test_kimi_install_writes_config_and_skills(self, tmp_path, monkeypatch):
        from typer.testing import CliRunner

        from basic_memory.cli.main import app as cli_app

        home = tmp_path / "home"
        home.mkdir()
        monkeypatch.setenv("HOME", str(home))
        # Skip the interactive confirm.
        result = CliRunner().invoke(
            cli_app,
            ["install", "remote", "--agent", "kimi-code", "--url", "https://x/mcp", "--yes"],
        )
        assert result.exit_code == 0, result.output

        config = json.loads((home / ".kimi-code" / "mcp.json").read_text())
        assert config["mcpServers"]["basic-memory"]["url"] == "https://x/mcp"

        skills_dir = home / ".kimi-code" / "skills"
        assert (skills_dir / "basic-memory-protocol" / "SKILL.md").is_file()
        # At least one bundled memory-* skill was copied.
        assert any(p.name.startswith("memory-") for p in skills_dir.iterdir())

    def test_dry_run_writes_nothing(self, tmp_path, monkeypatch):
        from typer.testing import CliRunner

        from basic_memory.cli.main import app as cli_app

        home = tmp_path / "home"
        home.mkdir()
        monkeypatch.setenv("HOME", str(home))
        result = CliRunner().invoke(
            cli_app,
            [
                "install",
                "remote",
                "--agent",
                "kimi-code",
                "--url",
                "https://x/mcp",
                "--dry-run",
            ],
        )
        assert result.exit_code == 0, result.output
        assert not (home / ".kimi-code").exists()

    def test_unknown_agent_rejected(self, tmp_path, monkeypatch):
        from typer.testing import CliRunner

        from basic_memory.cli.main import app as cli_app

        monkeypatch.setenv("HOME", str(tmp_path))
        result = CliRunner().invoke(
            cli_app,
            ["install", "remote", "--agent", "not-an-agent", "--url", "https://x/mcp", "--yes"],
        )
        assert result.exit_code != 0

    def test_claude_code_requires_token(self, tmp_path, monkeypatch):
        """The claude CLI header needs a literal token; refuse without one."""
        from typer.testing import CliRunner

        from basic_memory.cli.main import app as cli_app

        monkeypatch.setenv("HOME", str(tmp_path))
        result = CliRunner().invoke(
            cli_app,
            ["install", "remote", "--agent", "claude-code", "--url", "https://x/mcp", "--yes"],
        )
        assert result.exit_code != 0
        assert "--token" in result.output

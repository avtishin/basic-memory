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


class TestUpsertTomlSection:
    def test_appends_to_empty(self):
        from basic_memory.cli.commands.install_remote import upsert_toml_section

        result = upsert_toml_section("", "mcp_servers.basic-memory", 'url = "https://x/mcp"')
        assert "[mcp_servers.basic-memory]" in result
        assert 'url = "https://x/mcp"' in result

    def test_preserves_existing_sections_and_comments(self):
        from basic_memory.cli.commands.install_remote import upsert_toml_section

        existing = (
            '# my codex config\nmodel = "gpt-5"\n\n[mcp_servers.other]\nurl = "https://o/mcp"\n'
        )
        result = upsert_toml_section(existing, "mcp_servers.basic-memory", 'url = "https://x/mcp"')
        assert 'model = "gpt-5"' in result
        assert "# my codex config" in result
        assert "[mcp_servers.other]" in result
        assert "[mcp_servers.basic-memory]" in result

    def test_replaces_existing_section_idempotently(self):
        from basic_memory.cli.commands.install_remote import upsert_toml_section

        once = upsert_toml_section(
            '[mcp_servers.other]\nurl = "o"\n', "mcp_servers.basic-memory", 'url = "old"'
        )
        twice = upsert_toml_section(once, "mcp_servers.basic-memory", 'url = "new"')
        assert 'url = "old"' not in twice
        assert 'url = "new"' in twice
        assert twice.count("[mcp_servers.basic-memory]") == 1
        assert "[mcp_servers.other]" in twice

    def test_result_parses_as_toml(self):
        import tomllib

        from basic_memory.cli.commands.install_remote import upsert_toml_section

        result = upsert_toml_section(
            'model = "gpt-5"\n',
            "mcp_servers.basic-memory",
            'url = "https://x/mcp"\nhttp_headers = { "Authorization" = "Bearer t" }',
        )
        parsed = tomllib.loads(result)
        assert parsed["mcp_servers"]["basic-memory"]["url"] == "https://x/mcp"


class TestCodexInstall:
    def test_codex_install_writes_config_agents_and_skills(self, tmp_path, monkeypatch):
        from typer.testing import CliRunner

        from basic_memory.cli.main import app as cli_app

        home = tmp_path / "home"
        codex_dir = home / ".codex"
        codex_dir.mkdir(parents=True)
        (codex_dir / "config.toml").write_text('[mcp_servers.other]\nurl = "https://o/mcp"\n')
        (codex_dir / "skills").mkdir()  # host skills dir exists -> skills copied
        monkeypatch.setenv("HOME", str(home))

        result = CliRunner().invoke(
            cli_app,
            [
                "install",
                "remote",
                "--agent",
                "codex",
                "--url",
                "https://x/mcp",
                "--token",
                "t",
                "--yes",
            ],
        )
        assert result.exit_code == 0, result.output

        import tomllib

        parsed = tomllib.loads((codex_dir / "config.toml").read_text())
        assert parsed["mcp_servers"]["other"]["url"] == "https://o/mcp"
        assert parsed["mcp_servers"]["basic-memory"]["url"] == "https://x/mcp"

        agents_md = (codex_dir / "AGENTS.md").read_text()
        assert "Shared memory" in agents_md

        skills_dir = codex_dir / "skills"
        assert (skills_dir / "basic-memory-protocol" / "SKILL.md").is_file()

    def test_codex_skills_skipped_when_host_dir_absent(self, tmp_path, monkeypatch):
        from typer.testing import CliRunner

        from basic_memory.cli.main import app as cli_app

        home = tmp_path / "home"
        (home / ".codex").mkdir(parents=True)
        monkeypatch.setenv("HOME", str(home))

        result = CliRunner().invoke(
            cli_app,
            [
                "install",
                "remote",
                "--agent",
                "codex",
                "--url",
                "https://x/mcp",
                "--token",
                "t",
                "--yes",
            ],
        )
        assert result.exit_code == 0, result.output
        assert not (home / ".codex" / "skills").exists()
        assert "skip" in result.output.lower()

    def test_codex_requires_token(self, tmp_path, monkeypatch):
        from typer.testing import CliRunner

        from basic_memory.cli.main import app as cli_app

        monkeypatch.setenv("HOME", str(tmp_path))
        result = CliRunner().invoke(
            cli_app,
            ["install", "remote", "--agent", "codex", "--url", "https://x/mcp", "--yes"],
        )
        assert result.exit_code != 0
        assert "--token" in result.output


class TestSessionHooks:
    def test_kimi_hook_appended_and_idempotent(self):
        import tomllib

        from basic_memory.cli.commands.install_remote import (
            HOOK_MARKER,
            upsert_kimi_hook,
        )

        once = upsert_kimi_hook('default_model = "kimi-code/k3"\n')
        parsed = tomllib.loads(once)
        hooks = [h for h in parsed["hooks"] if HOOK_MARKER in h["command"]]
        assert len(hooks) == 1
        assert hooks[0]["event"] == "SessionStart"
        assert 'default_model = "kimi-code/k3"' in once

        twice = upsert_kimi_hook(once)
        assert twice == once

    def test_kimi_hook_preserves_existing_hooks(self):
        import tomllib

        from basic_memory.cli.commands.install_remote import upsert_kimi_hook

        existing = '[[hooks]]\nevent = "PreToolUse"\nmatcher = "Bash"\ncommand = "node check.mjs"\n'
        parsed = tomllib.loads(upsert_kimi_hook(existing))
        events = [h["event"] for h in parsed["hooks"]]
        assert "PreToolUse" in events
        assert "SessionStart" in events

    def test_claude_hook_merged_and_idempotent(self):
        from basic_memory.cli.commands.install_remote import HOOK_MARKER, upsert_claude_hook

        once = upsert_claude_hook({})
        entries = once["hooks"]["SessionStart"]
        assert any(HOOK_MARKER in h["command"] for e in entries for h in e["hooks"])

        twice = upsert_claude_hook(once)
        assert twice == once

    def test_claude_hook_preserves_existing(self):
        from basic_memory.cli.commands.install_remote import upsert_claude_hook

        existing = {
            "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "mine"}]}]},
            "other": 1,
        }
        merged = upsert_claude_hook(existing)
        commands = [h["command"] for e in merged["hooks"]["SessionStart"] for h in e["hooks"]]
        assert "mine" in commands
        assert merged["other"] == 1

    def test_kimi_install_with_hooks_flag(self, tmp_path, monkeypatch):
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
                "--yes",
                "--hooks",
            ],
        )
        assert result.exit_code == 0, result.output
        import tomllib

        parsed = tomllib.loads((home / ".kimi-code" / "config.toml").read_text())
        assert any(h["event"] == "SessionStart" for h in parsed["hooks"])

    def test_hooks_installed_by_default(self, tmp_path, monkeypatch):
        from typer.testing import CliRunner

        from basic_memory.cli.main import app as cli_app

        home = tmp_path / "home"
        home.mkdir()
        monkeypatch.setenv("HOME", str(home))
        result = CliRunner().invoke(
            cli_app,
            ["install", "remote", "--agent", "kimi-code", "--url", "https://x/mcp", "--yes"],
        )
        assert result.exit_code == 0, result.output
        import tomllib

        parsed = tomllib.loads((home / ".kimi-code" / "config.toml").read_text())
        assert any(h["event"] == "SessionStart" for h in parsed["hooks"])

    def test_no_hooks_flag_skips_hook(self, tmp_path, monkeypatch):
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
                "--yes",
                "--no-hooks",
            ],
        )
        assert result.exit_code == 0, result.output
        assert not (home / ".kimi-code" / "config.toml").exists()


class TestStatus:
    def test_status_reports_unconfigured(self, tmp_path, monkeypatch):
        from typer.testing import CliRunner

        from basic_memory.cli.main import app as cli_app

        monkeypatch.setenv("HOME", str(tmp_path / "home"))
        (tmp_path / "home").mkdir()
        result = CliRunner().invoke(cli_app, ["install", "remote", "--status"])
        assert result.exit_code == 0, result.output
        assert "kimi-code" in result.output
        assert "claude-code" in result.output
        assert "codex" in result.output
        assert "not configured" in result.output

    def test_status_reports_installed_kimi(self, tmp_path, monkeypatch):
        from typer.testing import CliRunner

        from basic_memory.cli.main import app as cli_app

        home = tmp_path / "home"
        home.mkdir()
        monkeypatch.setenv("HOME", str(home))
        runner = CliRunner()
        install = runner.invoke(
            cli_app,
            [
                "install",
                "remote",
                "--agent",
                "kimi-code",
                "--url",
                "https://x/mcp",
                "--yes",
                "--hooks",
            ],
        )
        assert install.exit_code == 0, install.output

        status = runner.invoke(cli_app, ["install", "remote", "--status", "--agent", "kimi-code"])
        assert status.exit_code == 0, status.output
        assert "https://x/mcp" in status.output
        assert "protocol" in status.output.lower()
        assert "hook" in status.output.lower()

    def test_status_is_read_only(self, tmp_path, monkeypatch):
        from typer.testing import CliRunner

        from basic_memory.cli.main import app as cli_app

        home = tmp_path / "home"
        home.mkdir()
        monkeypatch.setenv("HOME", str(home))
        CliRunner().invoke(cli_app, ["install", "remote", "--status"])
        assert not (home / ".kimi-code").exists()
        assert not (home / ".claude").exists()


class TestCaptureHooks:
    def test_kimi_capture_hooks_appended_and_idempotent(self):
        import tomllib

        from basic_memory.cli.commands.install_remote import (
            CAPTURE_HOOK_MARKER,
            upsert_kimi_hook,
        )

        once = upsert_kimi_hook("")
        parsed = tomllib.loads(once)
        events = [h["event"] for h in parsed["hooks"]]
        assert events.count("SessionEnd") == 1
        assert events.count("PreCompact") == 1
        assert events.count("SessionStart") == 1
        assert any(CAPTURE_HOOK_MARKER in h["command"] for h in parsed["hooks"])
        assert upsert_kimi_hook(once) == once

    def test_kimi_upgrade_adds_capture_to_legacy_install(self):
        """A config with only the old SessionStart hook gains the capture hooks."""
        from basic_memory.cli.commands.install_remote import (
            CAPTURE_HOOK_MARKER,
            HOOK_MARKER,
            upsert_kimi_hook,
        )

        legacy = f'[[hooks]]\nevent = "SessionStart"\ncommand = "echo x # {HOOK_MARKER}"\n'
        upgraded = upsert_kimi_hook(legacy)
        assert CAPTURE_HOOK_MARKER in upgraded
        assert upgraded.count("SessionStart") == 1

    def test_claude_pre_compact_capture_added(self):
        from basic_memory.cli.commands.install_remote import (
            CAPTURE_HOOK_MARKER,
            upsert_claude_hook,
        )

        merged = upsert_claude_hook({})
        pre_compact = merged["hooks"]["PreCompact"]
        commands = [h["command"] for e in pre_compact for h in e["hooks"]]
        assert any(CAPTURE_HOOK_MARKER in c for c in commands)
        assert upsert_claude_hook(merged) == merged

    def test_kimi_session_start_mentions_spool(self):
        from basic_memory.cli.commands.install_remote import SESSION_HOOK_COMMAND

        assert "session-spool.jsonl" in SESSION_HOOK_COMMAND
        assert "Uncaptured sessions" in SESSION_HOOK_COMMAND

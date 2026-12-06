# Spec Delta: V2 reversals — multi-file skills, default hooks, skill-forge

Status: approved by user 2026-12-06 (reverses three assumptions from
SPEC-skills-library.md and SPEC-agent-onboarding-v2.md)

## Objective

1. Skills may be folders (SKILL.md + companion text files), not only single
   files.
2. Session hooks install by default; `--no-hooks` opts out.
3. Skill-forge V1: agents draft skill candidates from accumulated memory into
   a `drafts/` area; a human promotes them into the library.

## New Behavior

**Multi-file skills.** A skill is the folder `<name>/` in the skills project:
`SKILL.md` plus companion *text* files at any depth (`references/*.md`,
`scripts/*.py`, …). `bm skills push <dir>` walks the folder and writes each
file through the canonical write path (`content_type` text/markdown for
`.md`/`.markdown`, text/plain otherwise); non-UTF-8 (binary) files are
rejected with a clear error. `bm skills push <file>` keeps single-file
behavior. `bm skills pull` materializes the whole folder. Managed-ness is
decided by the SKILL.md marker: in a managed skill folder companions are
overwritten freely; an unmanaged folder is a conflict and untouched.

**Default hooks.** `install remote` installs SessionStart hooks by default
for hosts that support them (claude-code, kimi-code); `--no-hooks` skips.
Codex keeps the "not supported" note. Idempotency and markers unchanged.

**Skill-forge V1.** No LLM in the CLI — the drafting intelligence is the
agent itself, guided by a bundled `skill-forge` skill:
- The skill instructs the agent: search memory for repeated patterns
  (recurring procedures, repeated instructions, stable preferences), draft
  each candidate as `drafts/<name>/SKILL.md` in the skills project via
  bm_write, and report drafts to the user. Never promote on its own.
- `bm skills list` shows drafts separately; `bm skills pull` never
  materializes `drafts/`.
- `bm skills promote <name>` moves `drafts/<name>/` to `<name>/` through the
  existing move-directory API — the human gate is this explicit command (or
  moving the note in the web UI).
- After promotion, normal `pull` distributes the skill to hosts.

## Success Criteria

1. Push a folder skill (SKILL.md + references/a.md + scripts/run.py), pull it
   to a host: identical tree; a binary file in the folder is rejected loudly.
2. `install remote` without flags installs the hook; `--no-hooks` leaves no
   hook; re-runs stay idempotent.
3. A note under `drafts/x/SKILL.md` appears in `list` as a draft, is skipped
   by `pull`, and `promote x` makes it a normal skill that `pull` installs.
4. The bundled `skill-forge` skill ships with the wheel and is copied by
   `install remote` alongside memory-* skills.

## Boundaries

- Never: auto-promote drafts without the human command; materialize drafts;
  write binary companions.
- Ask first: TOML dependency (unchanged — hand-rolled writer stays).
- Multi-file skills stay text-only in this version; binary assets are a
  future delta.

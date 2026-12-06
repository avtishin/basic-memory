# Spec Delta: skills-library V1 — skills as notes, one source of truth

Status: proposed
Module of: spec/capability-map.md (V2, module `skills-library`).

## Objective

Make an agent's skill set portable and editable like memory: skills live as
notes in a dedicated Basic Memory project, sync across machines with the
mechanisms memory already uses (hosted instance, cloud sync, git), and
materialize into each agent host's skill directory with one command. Edit a
skill once — every agent on every machine gets it.

Self-learning (drafting skills from memory) is explicitly out of scope
(user decision 2026-12-06) and remains a future module.

## Current Behavior

- Skills ship inside the basic-memory wheel (`basic_memory/data/skills`) and
  are copied to hosts by `install remote` — one-way, static, same for everyone.
- Personal/custom skills live as loose files in `~/.claude/skills/`,
  `~/.kimi-code/skills/`, etc., with no sync and no single source of truth.

## New Behavior

1. **Skills project**: a conventional Basic Memory project (default name
   `skills`, configurable) holds one folder per skill:
   `skills/<skill-name>/SKILL.md` as a note whose frontmatter carries the
   skill's `name`/`description` and whose body is the skill content.
   Companion files (references, scripts) are out of scope for V1 — skills are
   single-file; existing multi-file bundled skills keep working from the
   wheel and are not managed by this module.
2. **`bm skills pull [--agent ...]`**: read skill notes from the skills
   project and materialize them into the agent host's skill directory
   (`~/.claude/skills/<name>/SKILL.md`, `~/.kimi-code/skills/...`), the same
   directories `install remote` uses. Managed files carry a marker comment so
   pull never overwrites hand-installed or bundled skills it doesn't own;
   conflicts are reported, not clobbered.
3. **`bm skills push <path>`**: adopt a local skill file into the skills
   project as a note (create or update via the canonical write path), so a
   skill drafted on one machine becomes available everywhere after sync.
4. **`bm skills list`**: show skills in the project vs installed per host,
   with drift (version/checksum mismatch) highlighted.
5. Sync between machines is *not* a new mechanism: the skills project is an
   ordinary project on the hosted instance (agents on other machines see it
   over MCP; `bm cloud pull/push` covers file-level sync for local setups).

## Success Criteria

1. `bm skills push ./my-skill/SKILL.md` creates/updates the note; the note
   renders in the web UI like any other note.
2. `bm skills pull --agent kimi-code` (and `claude-code`) materializes all
   project skills into the host directory; a second pull is a no-op; a
   hand-edited unmanaged file with the same name is reported and skipped.
3. Editing the skill note (web UI or MCP) and re-pulling updates the host
   file; `bm skills list` shows the drift before the pull.
4. Works against a hosted instance over the normal client routing (no new
   auth or transport); unit + integration tests at the existing HTTP seam.

## Boundaries

- Always: materialize through the same host-directory logic as
  `install remote`; mark managed files; fail loudly on malformed skill notes
  (missing name/description).
- Ask first: multi-file skills (V2 backlog), auto-pull on session start
  (hooks territory), publishing to the bundled wheel set.
- Never: overwrite unmanaged skill files; treat skill notes as executable —
  they are data until a host loads them.

## Out of scope (deferred)

- Self-learning: drafting skill candidates from accumulated memory with a
  human approval gate (future `skill-forge` module).
- Multi-file skills, skill versioning/semver, a public skill registry.

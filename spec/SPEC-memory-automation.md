# Spec Delta: memory-automation — sleep-time consolidation and session capture

Status: proposed (V3, from docs/competitive-review.md gaps 3, 4)

## Objective

Two failure classes disappear: memory that is never tidied (consolidation
only runs when a human asks) and sessions that are never saved (capture
depends on the model remembering to).

## New Behavior

1. **Scheduled consolidation in `serve`.** A daily background task (config:
   `consolidation_schedule`, default off → opt-in via env, e.g. "04:00")
   runs a deterministic maintenance pass per project: orphan detection,
   duplicate-title report, stale-draft report, broken-wikilink scan. Results
   are written as a note `maintenance/YYYY-MM-DD.md` and surfaced on the UI
   status page. The pass is *report-only* — it never edits or deletes notes;
   acting on the report stays human/agent work (memory-curate skill).
2. **Session-capture hooks.** `install remote --hooks` (now default) also
   installs:
   - Claude Code: a `PreCompact` hook (the plugin pattern already used
     upstream) that appends a "capture session state via memory-capture
     before compaction" instruction;
   - Kimi Code: a `PreCompact` + `SessionEnd` hook entry (observation-only
     events per the Kimi hooks spec) writing the session id + cwd to a local
     spool file (`~/.basic-memory/session-spool.jsonl`) that the next
     session's SessionStart reminder mentions ("N uncaptured sessions").
   Honest limitation, stated in docs: hooks cannot run an LLM; they make
   capture *unmissable*, not automatic. True auto-capture (spool → drafted
   session note) is a follow-up once the spool exists.

## Success Criteria

1. With consolidation enabled, a daily note appears under `maintenance/`
   listing orphans/broken links for a seeded project; disabled by default;
   the task survives server restart and never writes outside `maintenance/`.
2. `install remote` (default flags) installs the capture hooks; `--no-hooks`
   skips all hooks; the spool file gains one line per ended Kimi session.
3. Unit tests for the consolidation pass (pure report functions) and hook
   upserts; seam test that the scheduler registers only when configured.

## Boundaries

- Never: auto-edit/auto-delete notes in consolidation; run LLM calls from
  the server (no API keys server-side).
- Ask first: changing the default schedule; new hook events beyond
  PreCompact/SessionEnd.
- Out of scope: spool-to-note auto-drafting (follow-up), cross-project
  consolidation.

# Task List: Hosted Web UI + MCP Endpoint Authentication

Plan: tasks/plan.md · Specs: spec/SPEC-serve-auth.md, spec/SPEC-web-ui.md

## Phase 1 — serve-auth

- [ ] Task 1: `auth_token` config field
  - Acceptance: `auth_token: str | None` on the config model; env `BASIC_MEMORY_AUTH_TOKEN`
    overrides; empty/whitespace value rejected with a clear validation error; never logged.
  - Verify: `just fast-test tests/<config tests>`; `just fast-check`
  - Files: `src/basic_memory/config_models.py`, config tests
  - Dependencies: none · Size: S

- [x] Task 2: `serve` command + composed app on loopback (walking skeleton)
  - Acceptance: `basic-memory serve` boots one uvicorn process serving `/v2` (existing routers),
    `/mcp` (FastMCP `http_app()` mounted, real handshake works), `/` (placeholder page when no
    bundle); API lifespan (container, DB, watch coordinator) AND MCP lifespan both start/stop
    cleanly; non-loopback host without token exits non-zero naming `BASIC_MEMORY_AUTH_TOKEN`;
    loopback without token starts; legacy `mcp` command untouched.
  - Verify: new unit tests (fail-closed rule) + new test-int boot test (handshake + `/v2` call
    in one session); `just fast-test` on touched paths
  - Files: `src/basic_memory/cli/commands/serve.py`, combined-app assembly beside
    `src/basic_memory/api/app.py`, placeholder static handling, tests
  - Dependencies: 1 · Size: M

- [x] Task 3: API auth middleware on `/v2` + `/proxy`
  - Acceptance: with token set, requests without/with wrong Bearer → 401 (constant-time
    compare); with correct token → normal responses; static UI + login exempt; without token
    (loopback mode) no auth required; MCP mount path not double-guarded by this middleware.
  - Verify: unit tests for accept/reject/exempt paths; test-int 401/200 round-trip
  - Files: middleware module, wiring in combined app, tests
  - Dependencies: 2 · Size: S

- [x] Task 4: FastMCP token verifier on `/mcp`
  - Acceptance: with token set, MCP requests without/with wrong token → 401; with token →
    initialize + tool list succeed; without token (loopback) unchanged.
  - Verify: test-int MCP handshake with and without Authorization header
  - Files: FastMCP construction (`StaticTokenVerifier` wiring), tests
  - Dependencies: 2 · Size: S

- [x] Task 5: Internal MCP→API hop authenticates
  - Acceptance: in-process httpx ASGI client injects `Authorization: Bearer <token>` from config
    when set; end-to-end hosted-mode test: external MCP client with token performs a real tool
    call (e.g. search) through `/mcp` → in-process API → success; no exemption logic in
    middleware; header never added for network-facing responses.
  - Verify: new test-int hosted-mode tool-call test; existing MCP tool suites stay green
  - Files: `src/basic_memory/mcp/async_client.py`, tests
  - Dependencies: 3, 4 · Size: S

- [x] **Checkpoint A (after Tasks 1–5):** hosted mode fully works — `just fast-check`, touched
  suites green, manual: `BASIC_MEMORY_AUTH_TOKEN=x basic-memory serve` + MCP client with/without
  token. Review with human before continuing.

- [x] Task 6: Full serve-auth integration seam suite
  - Acceptance: test-int suite covering all seven SPEC-serve-auth success criteria in one place
    (401/200 matrix, handshake, tool call, placeholder, loopback-no-token mode); 100% coverage
    on new code.
  - Verify: `just fast-test test-int/<new>`; coverage check on new modules
  - Files: `test-int/` new file(s)
  - Dependencies: 5 · Size: M

- [x] Task 7: Packaging + deploy wiring
  - Acceptance: Dockerfile multi-stage (UI build stage present but tolerant of missing `ui/`;
    runtime image copies bundle when built); `railway.toml` start command → `serve`; deploy docs
    (token setup, MCP client Authorization header config, private-networking alternative,
    migration note: tokenless deploys must set the variable); placeholder page documented.
  - Verify: `docker build` (or documented dry check if Docker unavailable); `just package-check`
  - Files: `Dockerfile`, `railway.toml`, `docs/`
  - Dependencies: 5 · Size: M

- [x] **Checkpoint B (module 1 complete):** `serve-auth` success criteria 1–7 all verified;
  `just test` (SQLite) green. Review with human before starting web-ui.

## Phase 2 — web-ui

- [x] Task 8: Static HTML mockups + design gate (approved 2026-12-05: login/project/note, dark dense style)
  - Acceptance: self-contained HTML files in `tasks/mockups/` (login, project shell with
    sidebar/tree/list/search, note view+edit) in the target dark dense style; human reviews in
    a browser and approves the look; approved mockups become the visual contract for Tasks
    10–16. Throwaway: not wired into any build.
  - Verify: human design review (explicit approval recorded in this list)
  - Files: `tasks/mockups/*.html`
  - Dependencies: none (can run during Phase 1) · Size: S

- [x] Task 9: `ui/` scaffold + typed API client + login
  - Acceptance: Vite+React+TS strict app in `ui/`; dev proxy to local `serve`; single typed
    fetch client (token from login, Bearer on every call, global 401 → login); login screen
    stores token in localStorage, wrong token shows error, reload keeps session; lint tool
    chosen (one only) + `npm run build` green.
  - Verify: `just ui-check` (typecheck+lint+build); manual login against local serve
  - Files: `ui/` (scaffold, `src/api/`, Login screen), root `justfile` (`ui-build`, `ui-check`)
  - Dependencies: Checkpoint B, 8 · Size: M

- [x] Task 10: Shell + project sidebar + switching
  - Acceptance: sidebar lists projects from `GET /v2/projects/`; selecting a project loads its
    view; active project persisted across reload; status entry present.
  - Verify: `just ui-check`; manual against seeded local instance
  - Files: `ui/src/screens/` Shell/Project stubs, client methods
  - Dependencies: 9 · Size: M

- [x] Task 11: Folder tree + note list
  - Acceptance: folder tree mirrors on-disk layout (directory router); selecting a folder lists
    its notes with titles; selecting a note opens the note route.
  - Verify: `just ui-check`; manual
  - Files: `ui/src/screens/Project/`
  - Dependencies: 10 · Size: M

- [x] Task 12: Note view + edit + save
  - Acceptance: markdown renders (links/observations legible); edit mode exposes raw markdown;
    save goes through the existing write endpoint and re-renders; save errors surfaced.
  - Verify: `just ui-check`; manual round-trip (edit in UI → visible via CLI/MCP)
  - Files: `ui/src/screens/Note/`
  - Dependencies: 11 · Size: M

- [x] Task 13: Note create + delete
  - Acceptance: new note (title, folder, body) creates via API and appears in list; delete with
    confirmation removes note and refreshes list.
  - Verify: `just ui-check`; manual
  - Files: `ui/src/screens/NewNote/`, Note delete affordance
  - Dependencies: 12 · Size: S

- [x] **Checkpoint C (after Tasks 9–13):** full note workflow usable in browser (spec success
  criteria 1, 3, 4). Review with human.

- [x] Task 14: Project search
  - Acceptance: search box queries the project via the search API; results list opens notes;
    empty/error states handled.
  - Verify: `just ui-check`; manual
  - Files: `ui/src/screens/Project/` search UI, client method
  - Dependencies: 10 · Size: S

- [x] Task 15: Project create + delete
  - Acceptance: create project from UI (path defaults under `BASIC_MEMORY_PROJECT_ROOT` when
    omitted); delete requires typed confirmation and uses existing API semantics; sidebar
    refreshes.
  - Verify: `just ui-check`; manual round-trip incl. files on disk
  - Files: `ui/src/screens/ProjectCreate/`, sidebar affordances
  - Dependencies: 10 · Size: M

- [x] Task 16: Status page
  - Acceptance: per-project index/sync status from `/v2/projects/{id}/status` + `/info`
    rendered readably; reachable from sidebar.
  - Verify: `just ui-check`; manual
  - Files: `ui/src/screens/Status/`
  - Dependencies: 10 · Size: S

- [x] Task 17: Ship wiring — Docker UI stage + package checks + docs
  - Acceptance: Dockerfile node stage builds `ui/dist` into the image; `serve` serves the real
    UI at `/` (placeholder only when bundle absent); `just package-check` gains
    `package-check-ui`; user docs (screens, token login); AGENTS.md updated if it documents
    commands/structure that changed.
  - Verify: `just package-check`; image smoke (build + run + browser/curl `/`)
  - Files: `Dockerfile`, `justfile`, `docs/`, `AGENTS.md`
  - Dependencies: 13, 14, 15, 16 · Size: M

- [x] **Checkpoint D (complete):** all SPEC-web-ui success criteria verified via the manual
  checklist; `just fast-check` + touched suites + `just package-check` green; ready for /review.

## Phase 3 — agent-onboarding V2 (spec/SPEC-agent-onboarding-v2.md)

- [x] Task 18: `install remote --agent codex`
  - Acceptance: merge [mcp_servers.basic-memory] into ~/.codex/config.toml (existing entries survive, idempotent); protocol block into ~/.codex/AGENTS.md; skills copied only if host skills dir exists; --dry-run works.
  - Verify: unit tests (TOML merge on fixtures); dry-run smoke
  - Files: src/basic_memory/cli/commands/install_remote.py, tests/cli/test_install_remote.py
  - Dependencies: none · Size: M

- [x] Task 19: SessionStart hooks (opt-in `--hooks`) for claude-code + kimi-code
  - Acceptance: hook formats verified against each host's docs; marked/idempotent upsert; installs a session-start memory reminder; documented uninstall; no hook without the flag.
  - Verify: unit tests for hook upsert on both config formats
  - Files: install_remote.py, tests
  - Dependencies: 18 · Size: M

- [x] Task 20: `install remote --status`
  - Acceptance: per host reports MCP config presence/target, skills installed, protocol present; read-only.
  - Verify: unit tests with tmp HOME fixtures
  - Files: install_remote.py, tests
  - Dependencies: 18 · Size: S

## Phase 4 — skills-library V1 (spec/SPEC-skills-library.md)

- [x] Task 21: skills core — parse/validate skill notes, host-dir mapping shared with install remote
  - Acceptance: pure functions: skill note path convention (skills/<name>/SKILL.md), frontmatter name/description validation (fail loudly), managed-file marker helpers; host skills-dir mapping reused by both commands.
  - Verify: unit tests
  - Files: src/basic_memory/skills_library.py (new), cli/commands/install_remote.py (reuse), tests
  - Dependencies: none · Size: M

- [x] Task 22: `bm skills push` + `bm skills list`
  - Acceptance: push adopts a local SKILL.md into the skills project via the canonical write API (create/update); list shows project vs installed per host with drift; malformed skills rejected with clear errors.
  - Verify: unit + integration (HTTP seam) tests
  - Files: cli/commands/skills.py (new), skills_library.py, tests
  - Dependencies: 21 · Size: M

- [x] Task 23: `bm skills pull --agent ...`
  - Acceptance: materializes project skills into host dirs; second pull no-op; unmanaged same-name files reported and skipped; edited note → updated file.
  - Verify: unit + integration tests; live round-trip smoke (push → edit → pull)
  - Files: cli/commands/skills.py, skills_library.py, tests
  - Dependencies: 22 · Size: M

- [x] **Checkpoint E:** V2 success criteria from both specs verified; suites green; PR updated.

## Phase 5 — V2 reversals (spec/SPEC-v2-reversals.md)

- [x] Task 24: hooks by default (`--hooks/--no-hooks`, default on) — 30/30 install tests
- [x] Task 25: multi-file skills (folder push/pull; md companions as notes, other text byte-identical via companion wrapping; binary rejected) — seam tests green
- [x] Task 26: skill-forge V1 (bundled memory-skill-forge skill, drafts/ convention, `bm skills promote`, drafts excluded from pull, packaging wired: wheel force-include, openclaw manifest, README/AGENTS lists) — 56/56 dist tests

- [x] **Checkpoint F:** reversals implemented; suites green.

## Phase 6 — V3 (specs: SPEC-memory-trust, SPEC-memory-automation, SPEC-memory-evals, SPEC-skills-interop)

### memory-trust
- [ ] Task 27: provenance recording — author kind (human/agent) + MCP client name on writes; surfaced in entity API responses. Verify: unit + seam tests.
- [ ] Task 28: review queue — API endpoint (agent-authored, not human-reviewed since) + "mark reviewed" action; Review screen in UI + sidebar badge. Verify: seam tests + ui build.
- [ ] Task 29: memory protocol v2 — temporality (@effective qualifiers), scratch/<agent>/ scopes convention, poisoning hygiene paragraph; installer block upgrades in place. Verify: installer tests.

### memory-automation
- [ ] Task 30: consolidation report pass — pure report functions (orphans, duplicate titles, broken wikilinks, stale drafts) + maintenance/YYYY-MM-DD.md note; opt-in schedule config; status page surface. Verify: unit tests + scheduler seam test.
- [ ] Task 31: capture hooks — PreCompact instruction hook (claude-code), PreCompact+SessionEnd spool hook (kimi-code), spool mention in SessionStart reminder. Verify: hook upsert tests.

### memory-evals
- [ ] Task 32: eval corpus + runner — test-int/evals/ seeded project + questions.yaml (~25 Q), hit@5/MRR scorer, @pytest.mark.eval, committed thresholds. Verify: eval fails on a deliberately broken ranking.

### skills-interop
- [ ] Task 33: export/import — `bm skills export` (canonical keys + markers stripped) and `bm skills import` (dir/zip via stdlib); round-trip byte-stability test.

- [ ] **Checkpoint G:** V3 criteria green; full local gate; PR updated.

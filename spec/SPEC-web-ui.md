# Spec: web-ui — Memory Management Web UI — V1

Module of: spec/capability-map.md (build order 2 of 2; depends on `serve-auth`)

## Objective

Give the owner of a (hosted or local) Basic Memory instance full management of their memory from
a browser — no MCP client required. Visual reference: the "Hermes Knowledge" app (dark, dense:
project sidebar, folder tree, note list with search, reading pane). Inspiration, not a
pixel-level target.

After this module, a user can: log in with the instance token; switch between projects; create
and delete projects; browse a project's folder tree; list, search, read, create, edit (raw
markdown), and delete notes; and check per-project index/sync status.

## Tech Stack

- React 18+ + Vite + TypeScript, in `ui/` at the repo root (own `package.json`, own justfile).
- Minimal dependencies: a small typed fetch client over `/v2`; router and markdown renderer at
  the builder's discretion; no state-management framework beyond what React provides.
- Served by `serve-auth`'s static mount at `/`; dev via Vite dev server proxying to a local
  `basic-memory serve` instance.

## Commands

```
UI dev:     cd ui && npm run dev        # proxies /v2 and /mcp to localhost:8000
UI build:   just ui-build               # npm ci + vite build → ui/dist
UI check:   just ui-check               # typecheck + lint + build
Package:    just package-check          # gains a package-check-ui target
```

## Project Structure

```
ui/                 → Vite app (src/, index.html, package.json, tsconfig, justfile)
ui/src/api/         → typed fetch client for /v2 (token from login, Bearer on every call)
ui/src/screens/     → Login, Shell (sidebar), Project (tree/list/search), Note, NewNote,
                      Status, ProjectCreate
src/basic_memory/   → thin API additions only if a gap is proven (owned by serve-auth's
                      boundary contract; candidates: none blocking — entity delete exists)
Dockerfile          → node build stage producing ui/dist, copied into the runtime image
justfile            → ui-build, ui-check, package-check-ui
```

## Code Style

TypeScript strict; functional components + hooks; one API client module (no ad-hoc fetch in
components); 401 anywhere → return to login. Python-side additions follow house style. UI copy
in English.

## Testing Strategy

- CI gate: `ui-check` (tsc typecheck + lint + production build). No browser e2e in V1
  (deferred, see capability map).
- Any thin Python endpoint added for the UI ships with unit tests per the 100% coverage policy
  and is exercised through the serve-auth HTTP seam.
- Manual verification checklist against a local `serve` instance: login → switch project →
  open note → edit → save → search → create note → delete note → create project → delete
  project → status page.

## Boundaries

- Always: talk to the API only through the typed client; handle 401 globally; keep the
  dependency list minimal and justified.
- Ask first: any new runtime dependency beyond router/markdown renderer; any change to v2 API
  response shapes (prefer thin additive endpoints); introducing a component library.
- Never: store the token anywhere but `localStorage`; bypass the API by reading files directly;
  ship node into the Python release pipeline (wheel stays UI-free).

## Success Criteria

1. Login screen accepts the instance token; wrong token → error; any later 401 → back to login;
   reload keeps the session.
2. Sidebar lists all projects; switching loads that project's folder tree and note list.
3. Folder tree + note list navigation matches the on-disk layout; search returns results and
   opens the note.
4. Note view renders markdown; edit mode saves raw markdown through the API and re-renders;
   create and delete (with confirmation) work.
5. Project create (path defaults under `BASIC_MEMORY_PROJECT_ROOT`) and delete (typed
   confirmation) work from the UI.
6. Status page shows per-project index/sync status from the API.
7. `just ui-check` and `just package-check` pass; the Docker image serves the built UI at `/`;
   a pip install without the bundle still serves the placeholder.

## Out of Scope (Deferred)

- Graph visualization, snapshots, importers, schema tooling, cloud workspace management — V2.
- Browser e2e suite — deferred (capability-map decision).
- Multi-user UI concerns (roles, per-user tokens) — blocked on OAuth (V2).
- Rich WYSIWYG markdown editing — V2; V1 is raw markdown + rendered preview.

## Open Questions

- None blocking. Builder chooses: router, markdown renderer, editor widget depth
  (textarea+preview vs CodeMirror if trivial), and lint toolchain (one tool only).

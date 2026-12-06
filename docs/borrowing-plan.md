# V4 Borrowing Plan: mem0 + supermemory

Date: 2026-12-06 · Sources: full inventories of [mem0ai/mem0](https://github.com/mem0ai/mem0)
(Apache-2.0, v1.0.4) and [supermemory](https://supermemory.ai/docs/self-hosting/quickstart)
(self-hosted server is closed-source; MIT covers SDKs/MCP/extensions/graph component).
User directive: borrow all functionality mem0 offers, and likewise from supermemory.

## Licensing ground rules

- **mem0 (Apache-2.0):** direct code copying permitted. Every borrowed file gets a
  header `# Derived from mem0ai/mem0 (Apache-2.0), <path>, modified` and an entry in a
  new `NOTICE` file. No copyleft; patent grant included.
- **supermemory (MIT, partial):** only the open parts are borrowable as code
  (MCP tool surface design, `@supermemory/memory-graph` React component, agent plugin
  patterns). The extraction/"dreaming" core is closed — adopted as documented ideas,
  reimplemented against our storage.
- **Excluded on principle:** mem0 telemetry (PostHog), platform upsell teasers
  (`notices.py`), hosted-platform clients, anything requiring LLM keys on the canonical
  write path (local-first stays non-negotiable; LLM features are opt-in layers).

## What "all functionality" means after triage

### Directly borrowed code (Phase V4-A — retrieval & history)

| Item | Source | Effort | Notes |
|---|---|---|---|
| Hybrid scoring fusion: BM25 sigmoid normalization (query-length adaptive) + additive combine + threshold gate | mem0 `utils/scoring.py` (~120 lines, pure stdlib) | S | Plugs into our SQLite FTS5 / Postgres FTS; their biggest benchmark lever |
| Memory history event log: ADD/UPDATE/DELETE with actor/role, old/new, soft-delete; `history(note_id)` API | mem0 `memory/storage.py` (~300 lines) | M | SQLAlchemy port; complements `db_version` CAS; feeds memory-trust provenance |
| Expiration lifecycle: `expires:` frontmatter + expired-filtering (`show_expired`) | mem0 payload `expiration_date` idea | S | Canonical (frontmatter), trivial filter |
| Forget with semantic dry-run: describe → preview matched set → apply by id | supermemory memory-operations design | M | Two-step contract copied verbatim from their docs |

### Reimplemented ideas (Phase V4-B — memory intelligence)

| Item | Source | Effort | Notes |
|---|---|---|---|
| Temporal fact semantics: `updates`/`extends`/`derives` relation types, `isLatest` retrieval filter, episode decay | supermemory graph-memory docs | M | Maps onto our observations + relation types; `derives` marks LLM-inferred facts (trust!) |
| Review queue for low-confidence inferred facts (approve/decline/undo) | supermemory memory-review | M | Merges with V3 memory-trust review queue — one queue, two sources (agent-written + inferred) |
| Per-project profile note (static/dynamic + topic buckets), injectable via MCP `bm_profile` | supermemory user-profiles | M | Derived, always-current note; their key insight: identity/preferences never win semantic search, so they live outside it |
| Entity-boost retrieval: embed entities, boost linked memories at search | mem0 `_compute_entity_boosts` | M | Our wikilink graph is the canonical entity source; borrow only the retrieval trick |
| spaCy entity extraction (LLM-free NER heuristics) | mem0 `entity_extraction.py` | M | Optional extra (spaCy + en_core_web_sm ~50MB); feeds the entity boost |
| Opt-in LLM curation pass: ADDITIVE_EXTRACTION_PROMPT, UUID→int anti-hallucination mapping, MD5 dedup — as a **background job**, never on the write path | mem0 `configs/prompts.py` + V3 pipeline architecture | L | The only LLM-key-requiring item; proposes note updates into the review queue |

### Adopted into UI/tooling (Phase V4-C)

| Item | Source | Effort | Notes |
|---|---|---|---|
| `@supermemory/memory-graph` React component over our relation graph | supermemory `packages/memory-graph` (MIT) | M | Fills our deferred graph visualization |
| MCP tool-surface additions: `bm_profile`, `bm_forget` (dry-run/apply), `bm_history` | supermemory MCP taxonomy + mem0 OpenMemory tools | S | Our surface stays a superset; `infer=False`-style verbatim store already matches our canonical writes |
| Namespace lifecycle ops: project merge / delete-with-move | supermemory namespace ops | M | Extends project_router; good copyable API design |
| Agent plugin capture patterns (turn capture hooks) | supermemoryai/* plugin repos (MIT) | M | Feeds V3 memory-automation Task 31 |

### Explicitly not borrowed (with reasons)

- **mem0 graph memory** — deleted upstream in 1.x; our wikilink relation graph is ahead.
- **19 vector-store backends** — we target SQLite-vec/pgvector by design; their qdrant
  default contradicts zero-dep.
- **Rerankers** (cohere/sentence-transformers) — heavy deps; revisit after the eval
  harness (V3 Task 32) shows fusion isn't enough.
- **Multimodal vision ingestion, procedural memory** — LLM-key features with low value
  over our skills library; revisit on demand.
- **SMFS** (memory-as-filesystem mount) — philosophically inverted vs markdown-canonical.
- **Platform telemetry / upsell / hosted clients** — against local-first ethos.

## Sequencing

V4-A (retrieval & history) → V4-B (intelligence) → V4-C (UI/tooling), each phase its
own SPECIFY→PLAN→BUILD cycle after V3 lands. The V3 eval harness (Task 32) is the
measuring stick: every V4-A retrieval change must move hit@5/MRR on the committed corpus.

## Measuring success

- V4-A: eval hit@5 improves from the 0.80 baseline on the same corpus; history API
  answers "who changed this note and when" for every write.
- V4-B: derived facts carry `derives` + confidence and land in the review queue;
  profile note stays current without search.
- V4-C: graph view renders the relation graph in the web UI; project merge is one call.

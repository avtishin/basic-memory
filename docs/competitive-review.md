# Competitive Review: Basic Memory hosted stack vs the agent-memory landscape

Date: 2026-12-06 · Scope: serve-auth + web-ui + agent-onboarding + skills-library + skill-forge (PR #1)

## Landscape (2025–2026)

The agent-memory category consolidated around: **Mem0/OpenMemory** (memory-as-a-service,
MCP server, scopes user/agent/run/app), **Zep/Graphiti** (temporal knowledge graph,
`valid_at`/`invalid_at` supersession), **Letta** (tiered memory: core/recall/archival,
sleep-time compute), **Supermemory**, **MemOS** (memory-as-OS abstraction). Cross-cutting
trends: consolidation/decay/forgetting as table stakes; temporal validity of facts;
MCP as the interoperability substrate ("memory protocols, not just products");
quality measured on public benchmarks (LoCoMo, LongMemEval); memory poisoning and
trust models as an emerging security topic.

Sources: [NomadX: AI Agent Memory in 2026](https://nomadx.ae/blog/ai-agent-memory-frameworks-ranked-2026/),
[Zylos: vector memory & retrieval](https://zylos.ai/research/2026-03-19-vector-memory-embedding-retrieval-ai-agents/),
[Universal Memory Protocol rationale](https://universalmemoryprotocol.io/rationale/),
[Reactify: persistent queryable knowledge](https://www.reactify-solutions.com/articles/ai-agent-memory-systems-2026),
[Bayesian trust vs memory poisoning (arXiv)](https://arxiv.org/html/2603.02240v1),
[OMEGA comparisons](https://omegamax.co/compare/zep),
[MCP auth 2026](https://rohitraj.tech/notes/mcp-server-authentication-oauth-guide-2026),
[MCP static-token acceptability for internal servers](https://m2ml.ai/post/mcp-server-oauth-21-pkce-resource-indicators-what-the-2026-spec-requires-cmp5l30av01bhxn0ku4iku1wk),
[MCP security checklist](https://corgea.com/learn/mcp-security-best-practices),
[scoped short-lived agent tokens](https://usehandler.dev/blog/mcp-server-authentication-best-practices).

## Where our design is confirmed by practice

- **Markdown files as canonical state + MCP as the interface** — the "portable substrate
  the user owns" direction; our zero-dependency deployment (no Docker/Qdrant/Neo4j)
  matches the positioning the market praises in OMEGA-style systems.
- **Static bearer token for a single-owner/team instance** — an accepted mode; public
  multi-client servers are the ones pushed to OAuth 2.1 + PKCE + RFC 9728.
  Fail-closed startup and 401 + WWW-Authenticate match published checklists.
- **Skill validation + human gate in skill-forge** — against the category's main fear
  (self-generated skill garbage).
- **Temporal validity** already exists in the core (SPEC-82 valid-time qualifiers) —
  the thing Zep built its product on.

## Gaps, ranked (challenge)

1. **Memory poisoning / trust.** N agents write into shared memory with no quarantine.
   Instruction-level poisoning (an imported note carrying "ignore previous instructions"
   that a later agent reads) is unmitigated. Assets already present: `note_authorship`.
   Direction: provenance surfacing + a "agent-written, not human-reviewed" queue in the UI.
2. **Retrieval quality is unmeasured.** No regression harness; a search change can
   silently degrade recall. Direction: a small eval set (seeded base + ~25 questions)
   in test-int, tracked over time.
3. **Consolidation is manual.** `memory-reflect`/`memory-defrag`/`memory-curate` exist
   as skills but run only when a human asks. Direction: scheduled server-side
   consolidation pass (sleep-time compute) in `serve`.
4. **No automatic session capture.** We install a SessionStart reminder but ignore
   session end. Direction: SessionEnd/PreCompact hook feeding `memory-capture` so
   "forgot to save" stops being a failure class.
5. ~~Auth next level (OAuth 2.1, scoped tokens)~~ — **descoped by user 2026-12-06.**
6. **Skills ecosystem interop.** Distribution is standardizing (`npx skills add`,
   registries). Our SKILL.md format is compatible; `bm skills` could export/import
   the registry layout so the library is portable beyond our own hosts.
7. **Temporality is not in the agent protocol.** The core supports valid-time
   qualifiers; agents are never told to use them. One protocol paragraph away.
8. **Memory scopes are convention-only.** Project-level isolation + folder
   conventions; no enforced per-agent scratch vs shared split. Acceptable at current
   scale; will leak with >3 active agents.

## Verdict

Architecturally mainstream or better (zero-dep, canonical files, human-gated skills).
Systemic gaps: **write-side trust, measurability, automatic consolidation**. Everything
else is tactics.

# Spec Delta: skills-interop — portable skill library

Status: proposed (V3, from docs/competitive-review.md gap 6)

## Objective

The skills library is portable across our own hosts but not beyond them.
Skill distribution is standardizing on the SKILL.md folder layout consumed by
`npx skills`-style CLIs and registries; speak that format natively.

## New Behavior

1. **`bm skills export [name] [--out dir]`**: writes skills from the project
   as a standard folder tree (`<name>/SKILL.md` + companions, markers and
   canonical-only frontmatter keys stripped: `title`/`type`/`permalink`
   removed, `name`/`description` and user keys kept) — a directory that can
   be committed to a repo, zipped, or consumed by `npx skills add ./dir`.
2. **`bm skills import <dir-or-zip>`**: the inverse — adopt an external
   skill folder (same validation as `push`; multi-file supported; binaries
   rejected as in V2).
3. **Round-trip guarantee**: export(import(x)) is byte-stable for the skill
   payload (modulo canonical frontmatter normalization, which is stripped on
   export anyway).
4. Docs: `docs/connecting-agents.md` gains a "sharing skills outside Basic
   Memory" section; no registry publishing in this version.

## Success Criteria

1. Export of a pushed folder skill produces a tree identical to the original
   source (frontmatter normalized); `npx skills add ./export/<name>`-style
   consumption works (verified manually once, documented).
2. Import of an external SKILL.md folder lands in the project and pulls to
   hosts unchanged.
3. Round-trip test in the seam suite; UI unaffected.

## Boundaries

- Never: publish to any remote registry; include the managed marker or
  canonical frontmatter keys in exports.
- Ask first: zip support if it pulls in new dependencies (stdlib zipfile is
  fine).
- Out of scope: registry accounts/auth, version pinning, private registries.

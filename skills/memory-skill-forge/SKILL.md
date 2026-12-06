---
name: memory-skill-forge
description: "Draft new skills from patterns in accumulated memory. Use when the user asks to turn recurring procedures into reusable skills or what skills to create."
---

# Memory Skill Forge

Turn patterns in the user's memory into **draft skills** they can review and
promote. You draft; the human decides. A draft only becomes a real skill when
the user runs `bm skills promote <name>` (or moves it out of `drafts/` in the
web UI).

## When to Use

- The user asks: "what skills should I create?", "turn how we do X into a
  skill", "learn from my memory".
- You notice the same procedure, checklist, or instruction pattern appearing
  in several session notes or decisions.

## How to Forge

1. **Mine the memory.** Search the relevant project(s) for repeated
   structure: `bm_search` for recurring procedures, `bm_recent` for what the
   user keeps doing, folder conventions, repeated tag clusters. A good
   candidate is a pattern that appeared **at least twice** and would be
   useful in future sessions.
2. **Draft the skill** as a note in the `skills` project under
   `drafts/<skill-name>/SKILL.md` (pass `project="skills"` explicitly). The
   note content is a complete SKILL.md document:

   ```markdown
   ---
   name: <kebab-case-name>
   description: "What the skill does. Use when <trigger situations>."
   ---

   # <Title>

   <When to use, steps, examples — specific enough that a fresh agent
   session can follow it without the original context.>
   ```

3. **Cite the evidence.** At the bottom of the draft, add a `## Source
   patterns` section linking the notes that motivated it with [[wikilinks]],
   so the reviewer can judge whether the generalization is fair.
4. **Report, don't promote.** Tell the user what you drafted and where.
   Never move a draft out of `drafts/`, never present a draft as an
   installed skill.

## Rules

- One pattern, one draft. Do not merge unrelated procedures.
- Drafts are proposals, not truths: write the description so the trigger
  conditions are checkable, not aspirational.
- If a pattern is already covered by an existing skill (check the `skills`
  project root first), propose an **edit** to that skill instead of a new
  draft — still as a draft note (`drafts/<existing-name>/SKILL.md`).
- Never include secrets, credentials, or personal data from the memory in a
  draft.

# Memory retrieval evals

A small, deterministic harness that turns retrieval quality into a number.

- `corpus/` — a seeded project (~40 notes): decisions, sessions, runbooks,
  research, people, projects, and a `scratch/` folder. Mixed Russian/English,
  wikilinks, tags, valid-time facts, and deliberate near-duplicates.
- `questions.yaml` — ~25 queries with expected top-5 hits (`expect`) and
  optional `not_expect` traps.

## Running

```bash
uv run pytest test-int/test_memory_evals.py -m eval -q
```

The runner boots the real app over the corpus, runs every question through
the real search path, and reports **hit@5** and **MRR**. The test fails below
the committed thresholds in `test_memory_evals.py` — raising them is a
deliberate PR act, like the skills-dist list.

## Adding questions

**Every retrieval bug fix lands with its question.** Add the failing query to
`questions.yaml` with the note that should have ranked; watch the eval fail;
fix the ranking; watch it pass. Keep questions phrased the way users and
agents actually ask, not the way the index stores titles.

## Regenerating the corpus

The corpus is plain markdown — edit it like any notes. After changing it,
re-run the eval and adjust thresholds only with a stated reason in the PR.

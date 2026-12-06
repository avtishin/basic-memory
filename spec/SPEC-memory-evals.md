# Spec Delta: memory-evals — retrieval quality as a regression gate

Status: proposed (V3, from docs/competitive-review.md gap 2)

## Objective

A search/retrieval change can silently degrade recall today. Add a small,
deterministic eval harness so retrieval quality is a number in CI, not a
feeling.

## New Behavior

1. **Eval corpus**: a seeded fixture project (~40 notes: decisions, sessions,
   runbooks, wikilinks, tags, valid-time facts, Russian+English mix) checked
   into `test-int/evals/` as markdown, plus `questions.yaml`: ~25 questions
   with expected note ids (exact-hit) and expected-not-to-rank entries.
2. **Runner**: `test-int/test_memory_evals.py` boots the app on the seeded
   corpus, runs each question through the real search path (text + filters;
   semantic if enabled), and scores hit@5 / MRR. Marked `@pytest.mark.eval`
   so it can run as its own CI step.
3. **Thresholds, not snapshots**: the test fails below a committed baseline
   (initial thresholds set from the first measured run, minus a small
   margin); the score is printed for trend-watching. Raising thresholds is a
   deliberate PR act, like the skills-dist list.
4. Baseline documented in `test-int/evals/README.md`: how to regenerate, how
   to add questions (every retrieval bug fix must add its question).

## Success Criteria

1. The harness runs in CI on both backends and prints hit@5/MRR.
2. Deliberately breaking ranking (e.g. dropping title boost) fails the eval.
3. Every future retrieval bug fix lands with its question (enforced by
   review convention, documented in the README).

## Boundaries

- Never: call external LLM APIs in the eval (deterministic, offline).
- Ask first: adding semantic/embedding modes to the matrix (model downloads
  in CI).
- Out of scope: public benchmark suites (LongMemEval) — a later, larger step.

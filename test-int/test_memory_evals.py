"""Retrieval eval harness: hit@5 / MRR over a seeded corpus (spec/SPEC-memory-evals.md).

Seeds a project from test-int/evals/corpus, runs every question in
questions.yaml through the real search path, and fails below the committed
thresholds. Deterministic and offline: no external APIs, no LLM calls.
"""

from pathlib import Path

import pytest
import yaml

EVALS_DIR = Path(__file__).parent / "evals"
CORPUS_DIR = EVALS_DIR / "corpus"

# Baseline set from the first measured run (see README); raise deliberately.
MIN_HIT_AT_5 = 0.80
MIN_MRR = 0.55

pytestmark = [pytest.mark.asyncio, pytest.mark.eval]


def _load_questions() -> list[dict]:
    data = yaml.safe_load((EVALS_DIR / "questions.yaml").read_text())
    return data["questions"]


async def _seed_corpus(client, project_external_id: str) -> None:
    """Write every corpus note into the project through the canonical path."""
    for note_path in sorted(CORPUS_DIR.rglob("*.md")):
        relative = note_path.relative_to(CORPUS_DIR)
        directory = "/".join(relative.parts[:-1]) or "/"
        response = await client.post(
            f"/v2/projects/{project_external_id}/knowledge/write",
            json={
                "note": {
                    "title": note_path.stem,
                    "directory": directory,
                    "file_name": note_path.name,
                    "content": note_path.read_text(),
                },
                "overwrite": True,
            },
        )
        assert response.status_code == 200, f"{relative}: {response.text}"


async def _search_rows(client, project_external_id: str, query: str, limit: int = 5) -> list[dict]:
    # The v2 search endpoint speaks the HTTP QUERY method; httpx accepts it.
    response = await client.request(
        "QUERY",
        f"/v2/projects/{project_external_id}/search/?page_size={limit}",
        json={"text": query},
    )
    assert response.status_code == 200, response.text
    return response.json()["results"]


def _corpus_title_to_file() -> dict[str, str]:
    """Map corpus note titles (frontmatter, else stem) to their project file_path."""
    mapping: dict[str, str] = {}
    for note_path in sorted(CORPUS_DIR.rglob("*.md")):
        relative = note_path.relative_to(CORPUS_DIR).as_posix()
        title = note_path.stem
        text = note_path.read_text()
        if text.startswith("---"):
            for line in text.split("---", 2)[1].splitlines():
                if line.startswith("title:"):
                    title = line.split(":", 1)[1].strip()
                    break
        mapping[title] = relative
    return mapping


def _row_matches(row: dict, expected_file: str) -> bool:
    """A row hits the expected note when its file_path is that note's file —
    observation/relation hits carry the parent note's file_path too."""
    return row.get("file_path") == expected_file


async def test_retrieval_quality_meets_baseline(client, test_project):
    await _seed_corpus(client, test_project.external_id)
    questions = _load_questions()

    hits = 0
    reciprocal_ranks: list[float] = []
    failures: list[str] = []

    title_to_file = _corpus_title_to_file()
    for entry in questions:
        rows = await _search_rows(client, test_project.external_id, entry["q"])
        expected_files = [title_to_file[t] for t in entry["expect"]]

        hit_rank = next(
            (
                rank
                for rank, row in enumerate(rows, start=1)
                if any(_row_matches(row, f) for f in expected_files)
            ),
            None,
        )
        if hit_rank is not None:
            hits += 1
            reciprocal_ranks.append(1.0 / hit_rank)
        else:
            reciprocal_ranks.append(0.0)
            got = [row.get("file_path") for row in rows]
            failures.append(f"MISS  {entry['q']!r}: expected {entry['expect']}, got {got}")

        banned_files = [title_to_file[t] for t in entry.get("not_expect", [])]
        for banned, banned_file in zip(entry.get("not_expect", []), banned_files):
            if any(_row_matches(row, banned_file) for row in rows):
                failures.append(f"TRAP  {entry['q']!r}: {banned!r} ranked in top-5")

    total = len(questions)
    hit_at_5 = hits / total
    mrr = sum(reciprocal_ranks) / total
    report = f"hit@5={hit_at_5:.2f} mrr={mrr:.2f} over {total} questions"
    print(f"\nEVAL {report}")
    for line in failures:
        print(f"EVAL {line}")

    assert hit_at_5 >= MIN_HIT_AT_5, f"{report} below hit@5 baseline {MIN_HIT_AT_5}\n" + "\n".join(failures)
    assert mrr >= MIN_MRR, f"{report} below MRR baseline {MIN_MRR}\n" + "\n".join(failures)


def test_eval_scoring_logic_detects_misses():
    """Meta-test on the scoring logic itself (pure, no search involved).

    Semantic fallback means even a gibberish query returns neighbors, so a
    'broken query' cannot prove the harness measures anything — the scoring
    rules can. A row hits only its own note's file_path; anything else is a
    miss.
    """
    rows = [
        {"title": "fact: something", "file_path": "decisions/adr-002-postgres.md"},
        {"title": "adr-001-static-token-for-hosted-auth", "file_path": "decisions/adr-001-token-auth.md"},
    ]
    assert _row_matches(rows[1], "decisions/adr-001-token-auth.md")
    assert not _row_matches(rows[0], "decisions/adr-001-token-auth.md")
    assert not _row_matches({"title": "ADR-001 Static token for hosted auth"}, "decisions/adr-001-token-auth.md")

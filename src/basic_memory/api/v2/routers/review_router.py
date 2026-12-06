"""Review queue: agent-authored notes awaiting a human touch (spec/SPEC-memory-trust.md).

The queue is a query, not a lock: agent writes land immediately (the shared
memory stays fast), and this endpoint surfaces the ones whose latest author
is an agent so a human can review them. "Mark reviewed" is the ordinary
write path with human provenance — the note's updated_by changes and it
leaves the queue; no separate review state exists to drift.
"""

from fastapi import APIRouter, Path

from basic_memory.deps import EntityServiceV2ExternalDep, SearchServiceV2ExternalDep
from basic_memory.schemas.review import ReviewQueueItem, ReviewQueueResponse
from basic_memory.schemas.search import SearchItemType, SearchQuery
from basic_memory.api.v2.routers.search_router import to_search_results

router = APIRouter(prefix="/review", tags=["review-v2"])

# Frontmatter provenance stamps look like "agent:<client>" / "human:<surface>".
# The metadata filter grammar has no prefix operator, so the queue selects the
# agent namespace as a lexicographic range: every string in ["agent:", "agent;")
# starts with "agent:" (':' is the byte before ';').
AGENT_AUTHOR_RANGE = {"$gte": "agent:", "$lt": "agent;"}


@router.get(
    "/queue",
    response_model=ReviewQueueResponse,
)
async def review_queue(
    search_service: SearchServiceV2ExternalDep,
    entity_service: EntityServiceV2ExternalDep,
    project_id: str = Path(..., description="Project external UUID"),
    page_size: int = 100,
) -> ReviewQueueResponse:
    """List notes whose latest accepted write was stamped by an agent."""
    query = SearchQuery(
        metadata_filters={"updated_by": AGENT_AUTHOR_RANGE},
        entity_types=[SearchItemType.ENTITY],
    )
    results = await search_service.search(query, limit=page_size, offset=0)
    rows = await to_search_results(
        entity_service,
        results,
        project_external_ids={},
    )
    # The author stamp lives in the search-index metadata of each matched row;
    # hydrate titles/paths through the entity service but read updated_by from
    # the index rows (aligned by file_path).
    author_by_path = {row.file_path: (row.metadata or {}).get("updated_by") for row in results}
    items = [
        ReviewQueueItem(
            external_id=row.external_id or "",
            title=row.title,
            file_path=row.file_path,
            updated_by=author_by_path.get(row.file_path),
        )
        for row in rows
        if row.external_id
    ]
    return ReviewQueueResponse(items=items, total=len(items))

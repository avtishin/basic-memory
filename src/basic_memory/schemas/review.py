"""Review-queue schemas (spec/SPEC-memory-trust.md)."""

from pydantic import BaseModel


class ReviewQueueItem(BaseModel):
    """One agent-authored note awaiting human review."""

    external_id: str
    title: str
    file_path: str
    updated_by: str | None = None


class ReviewQueueResponse(BaseModel):
    items: list[ReviewQueueItem]
    total: int

"""Maintenance endpoints: collect the consolidation report and write it as a note.

The pass is report-only (spec/SPEC-memory-automation.md): it never edits or
deletes knowledge. `run` writes the rendered report to
``maintenance/<date>.md`` with agent provenance (``agent:maintenance``), so
the pass itself shows up in the review queue like any agent write.
"""

from datetime import date

from typing import Annotated

from fastapi import APIRouter, Path
from loguru import logger
from pydantic import BaseModel
from sqlalchemy import func, select

from basic_memory.deps import (
    EntityRepositoryV2ExternalDep,
    NoteContentMutationServiceDep,
    NoteContentMaterializationProviderDep,
    ProjectExternalIdPathDep,
    SessionDep,
)
from basic_memory.maintenance import (
    MaintenanceReport,
    find_broken_links,
    find_duplicate_titles,
    maintenance_note_path,
    render_report_note,
)
from basic_memory.models.knowledge import Entity, Relation


class MaintenanceReportResponse(BaseModel):
    project_external_id: str
    day: str
    orphans: list[str]
    duplicate_titles: list[str]
    broken_links: list[str]
    is_clean: bool


class MaintenanceRunResponse(MaintenanceReportResponse):
    note_file_path: str


router = APIRouter(prefix="/maintenance", tags=["maintenance-v2"])


async def _collect(session, project_id: int, project_external_id: str) -> MaintenanceReport:
    """Gather report inputs with three narrow read queries."""
    from basic_memory.repository.entity_repository import EntityRepository

    entity_repository = EntityRepository(project_id)
    orphans = await entity_repository.find_without_relations(session)

    duplicate_rows = await session.execute(
        select(Entity.title, func.count())
        .where(Entity.project_id == project_id)
        .group_by(func.lower(Entity.title))
        .having(func.count() > 1)
    )
    # find_duplicate_titles expects the raw title list; feed each duplicated
    # title twice so its counter logic reports it exactly once.
    duplicated_titles: list[str] = []
    for title, count in duplicate_rows.all():
        duplicated_titles.extend([title] * count)

    broken_rows = await session.execute(
        select(Entity.title, Relation.to_name)
        .join(Entity, Relation.from_id == Entity.id)
        .where(Relation.project_id == project_id, Relation.to_id.is_(None))
    )

    known_titles = set(
        (await session.execute(select(Entity.title).where(Entity.project_id == project_id)))
        .scalars()
        .all()
    )

    return MaintenanceReport(
        project=project_external_id,
        day=date.today(),
        orphans=tuple(sorted(entity.title for entity in orphans)),
        duplicate_titles=find_duplicate_titles(duplicated_titles),
        broken_links=find_broken_links(
            [(title, to_name) for title, to_name in broken_rows.all()], known_titles
        ),
    )


def _response(report: MaintenanceReport, project_external_id: str) -> MaintenanceReportResponse:
    return MaintenanceReportResponse(
        project_external_id=project_external_id,
        day=report.day.isoformat(),
        orphans=list(report.orphans),
        duplicate_titles=list(report.duplicate_titles),
        broken_links=list(report.broken_links),
        is_clean=report.is_clean,
    )


@router.get("/report", response_model=MaintenanceReportResponse)
async def maintenance_report(
    project_id: ProjectExternalIdPathDep,
    session: SessionDep,
    project_external_id: Annotated[str, Path(alias="project_id")],
) -> MaintenanceReportResponse:
    """Collect the consolidation report without writing anything."""
    report = await _collect(session, project_id, project_external_id)
    return _response(report, project_external_id)


@router.post("/run", response_model=MaintenanceRunResponse)
async def maintenance_run(
    project_id: ProjectExternalIdPathDep,
    entity_repository: EntityRepositoryV2ExternalDep,
    session: SessionDep,
    note_content_mutation_service: NoteContentMutationServiceDep,
    note_content_materialization_provider: NoteContentMaterializationProviderDep,
    project_external_id: Annotated[str, Path(alias="project_id")],
) -> MaintenanceRunResponse:
    """Collect the report and write it as maintenance/<date>.md."""
    from basic_memory.schemas.base import Entity as EntitySchema

    report = await _collect(session, project_id, project_external_id)
    directory, file_name = maintenance_note_path(report.day)
    accepted = await note_content_mutation_service.write_note(
        project_external_id=project_external_id,
        data=EntitySchema(
            title=f"Maintenance {report.day.isoformat()}",
            directory=directory,
            file_name=file_name,
            content=render_report_note(report),
        ),
        overwrite=True,
        entity_repository=entity_repository,
        permalink_candidates=(),
        user_profile_id=None,
        source="maintenance",
        actor_kind="agent",
        actor_name="maintenance",
    )
    change = getattr(accepted, "change", None)
    if change is not None:
        await note_content_materialization_provider.materialize_write_change(change)
    logger.info(f"Maintenance pass for {project_external_id}: clean={report.is_clean}")
    response = _response(report, project_external_id)
    return MaintenanceRunResponse(
        **response.model_dump(), note_file_path=f"{directory}/{file_name}"
    )

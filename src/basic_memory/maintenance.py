"""Consolidation report pass (spec/SPEC-memory-automation.md).

A deterministic, report-only maintenance sweep: it finds orphans, duplicate
titles, broken wikilinks, and stale drafts, and renders the findings as one
markdown note under ``maintenance/``. It never edits or deletes knowledge —
acting on the report is human/agent work (the memory-curate skill).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True, slots=True)
class MaintenanceReport:
    """Findings of one consolidation pass over a project."""

    project: str
    day: date
    orphans: tuple[str, ...] = ()  # note titles with no relations in either direction
    duplicate_titles: tuple[str, ...] = ()  # titles carried by more than one note
    broken_links: tuple[str, ...] = ()  # "source -> [[target]]" with no such note
    stale_drafts: tuple[str, ...] = ()  # draft skill names older than the threshold

    @property
    def is_clean(self) -> bool:
        return not (self.orphans or self.duplicate_titles or self.broken_links or self.stale_drafts)


def find_duplicate_titles(titles: list[str]) -> tuple[str, ...]:
    """Titles that appear more than once (case-insensitive comparison)."""
    seen: dict[str, int] = {}
    display: dict[str, str] = {}
    for title in titles:
        key = title.strip().lower()
        seen[key] = seen.get(key, 0) + 1
        display.setdefault(key, title.strip())
    return tuple(sorted(display[key] for key, count in seen.items() if count > 1))


def find_broken_links(links: list[tuple[str, str]], known_titles: set[str]) -> tuple[str, ...]:
    """(source_title, link_target) pairs whose target matches no known title."""
    known = {title.strip().lower() for title in known_titles}
    return tuple(
        sorted(
            f"{source} -> [[{target}]]"
            for source, target in links
            if target.strip().lower() not in known
        )
    )


def render_report_note(report: MaintenanceReport) -> str:
    """Render the report as the maintenance/YYYY-MM-DD.md note content."""
    lines = [
        "---",
        f"title: Maintenance {report.day.isoformat()}",
        "type: maintenance-report",
        "tags: [maintenance]",
        "---",
        "",
        f"# Maintenance {report.day.isoformat()}",
        "",
        f"Consolidation report for **{report.project}**. Report-only: acting on",
        "these findings is human/agent work (see the memory-curate skill).",
        "",
    ]
    if report.is_clean:
        lines += [
            "## All clear",
            "",
            "- [fact] No orphans, duplicates, broken links, or stale drafts found.",
            "",
        ]
        return "\n".join(lines)

    def section(heading: str, category: str, items: tuple[str, ...]) -> None:
        if not items:
            return
        lines.extend([f"## {heading}", ""])
        lines.extend(f"- [{category}] {item}" for item in items)
        lines.append("")

    section("Orphan notes", "orphan", report.orphans)
    section("Duplicate titles", "duplicate", report.duplicate_titles)
    section("Broken wikilinks", "broken-link", report.broken_links)
    section("Stale drafts", "stale-draft", report.stale_drafts)
    return "\n".join(lines)


def maintenance_note_path(day: date) -> tuple[str, str]:
    """(directory, file_name) for the report note."""
    return "maintenance", f"{day.isoformat()}.md"


def seconds_until_next(hhmm: str, now: "datetime") -> float:
    """Seconds from `now` until the next local HH:MM (today or tomorrow)."""
    from datetime import timedelta

    hour, minute = (int(part) for part in hhmm.split(":"))
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()

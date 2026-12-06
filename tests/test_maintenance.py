"""Unit tests for the consolidation report pass."""

from datetime import date

from basic_memory.maintenance import (
    MaintenanceReport,
    find_broken_links,
    find_duplicate_titles,
    maintenance_note_path,
    render_report_note,
)


class TestFindDuplicateTitles:
    def test_detects_case_insensitive_duplicates(self):
        assert find_duplicate_titles(["Deploy Plan", "deploy plan", "Other"]) == ("Deploy Plan",)

    def test_unique_titles_pass(self):
        assert find_duplicate_titles(["A", "B"]) == ()


class TestFindBrokenLinks:
    def test_broken_target_reported(self):
        links = [("Note A", "Missing Note"), ("Note B", "Existing")]
        assert find_broken_links(links, {"Existing"}) == ("Note A -> [[Missing Note]]",)

    def test_case_insensitive_match(self):
        assert find_broken_links([("A", "existing")], {"Existing"}) == ()


class TestRenderReportNote:
    def test_clean_report(self):
        report = MaintenanceReport(project="demo", day=date(2026, 12, 6))
        content = render_report_note(report)
        assert "All clear" in content
        assert "type: maintenance-report" in content

    def test_findings_rendered_as_observations(self):
        report = MaintenanceReport(
            project="demo",
            day=date(2026, 12, 6),
            orphans=("Lonely Note",),
            broken_links=("A -> [[B]]",),
        )
        content = render_report_note(report)
        assert "- [orphan] Lonely Note" in content
        assert "- [broken-link] A -> [[B]]" in content
        assert not report.is_clean

    def test_note_path(self):
        assert maintenance_note_path(date(2026, 12, 6)) == ("maintenance", "2026-12-06.md")

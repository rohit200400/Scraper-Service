from datetime import date, datetime, timezone

from scraper.reporting import generate_company_report, save_company_report
from scraper.utils.health import HealthRecord, write_health_record
from scraper.utils.stats import ScraperStats, StatsService


def test_company_health_record_uses_source_company_path(tmp_path):
    record = HealthRecord(
        source="greenhouse",
        source_type="ats",
        company="databricks",
        status="success",
        jobs_found=52,
        duration_seconds=2.9,
        timestamp=datetime(2026, 8, 15, 8, 0, 0, tzinfo=timezone.utc),
    )

    path = write_health_record(record, root=tmp_path)

    assert path.parent == tmp_path / "greenhouse" / "databricks"
    saved = HealthRecord.model_validate_json(path.read_text(encoding="utf-8"))
    assert saved.company == "databricks"
    assert saved.source_type == "ats"


def test_company_stats_roundtrip(tmp_path):
    service = StatsService(root=tmp_path)
    stats = ScraperStats(
        source="greenhouse",
        source_type="ats",
        company="databricks",
        date="2026-08-15",
        jobs_scraped=52,
        new_jobs=50,
        duplicates=2,
        validation_failures=1,
    )

    service.record(stats, run_date=date(2026, 8, 15))
    loaded = service.load("greenhouse", date(2026, 8, 15), company="databricks")

    assert loaded is not None
    assert loaded.company == "databricks"
    assert loaded.new_jobs == 50


def test_company_quality_report(tmp_path):
    write_health_record(
        HealthRecord(
            source="workday",
            source_type="ats",
            company="microsoft",
            status="success",
            new_jobs=125,
            validation_failures=4,
            duration_seconds=2.9,
            timestamp=datetime(2026, 8, 15, 8, 0, 0, tzinfo=timezone.utc),
        ),
        root=tmp_path / "health",
    )

    report = generate_company_report("microsoft", "workday", "ats", health_root=tmp_path / "health")
    assert report["company"] == "microsoft"
    assert report["source"] == "workday"
    assert report["success_rate"] == "100%"
    assert report["health"] == "healthy"
    assert report["validation_failures"] == 4

    path = save_company_report(
        "microsoft", "workday", "ats", root=tmp_path / "reports", health_root=tmp_path / "health"
    )
    assert path == tmp_path / "reports" / "companies" / "microsoft.json"
    assert path.exists()
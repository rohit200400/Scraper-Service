from datetime import datetime, timezone

from scraper.reporting import generate_report, save_report
from scraper.utils.health import HealthRecord, write_health_record


def test_generate_report_with_no_history_returns_unknown(tmp_path):
    report = generate_report("remoteok", health_root=tmp_path)
    assert report["health"] == "unknown"
    assert report["success_rate"] == "0%"
    assert report["records_collected"] == 0


def test_generate_report_computes_success_rate_and_health(tmp_path):
    write_health_record(
        HealthRecord(
            source="remoteok", status="success", new_jobs=10, validation_failures=1,
            duration_seconds=1.0, timestamp=datetime(2026, 8, 14, 8, 0, tzinfo=timezone.utc),
        ),
        root=tmp_path,
    )
    write_health_record(
        HealthRecord(
            source="remoteok", status="success", new_jobs=5, validation_failures=2,
            duration_seconds=1.0, timestamp=datetime(2026, 8, 15, 8, 0, tzinfo=timezone.utc),
        ),
        root=tmp_path,
    )
    write_health_record(
        HealthRecord(
            source="remoteok", status="failed", duration_seconds=0.2, error="boom",
            timestamp=datetime(2026, 8, 15, 9, 0, tzinfo=timezone.utc),
        ),
        root=tmp_path,
    )

    report = generate_report("remoteok", health_root=tmp_path)

    assert report["records_collected"] == 15
    assert report["validation_failures"] == 3
    assert report["success_rate"] == "67%"
    assert report["health"] == "degraded"


def test_save_report_writes_file(tmp_path):
    write_health_record(
        HealthRecord(
            source="remoteok", status="success", new_jobs=1,
            duration_seconds=1.0, timestamp=datetime(2026, 8, 15, 8, 0, tzinfo=timezone.utc),
        ),
        root=tmp_path / "health",
    )

    path = save_report("remoteok", root=tmp_path / "reports", health_root=tmp_path / "health")
    assert path.exists()
    assert path.name == "remoteok.json"

from datetime import datetime, timezone

from scraper.utils.health import HealthRecord, write_health_record


def test_write_health_record_creates_file(tmp_path):
    record = HealthRecord(
        source="remoteok",
        status="success",
        jobs_found=10,
        new_jobs=3,
        duplicates=7,
        validation_failures=1,
        duration_seconds=1.23,
        timestamp=datetime(2026, 8, 15, 8, 0, 0, tzinfo=timezone.utc),
    )

    path = write_health_record(record, root=tmp_path)

    assert path.exists()
    assert path.parent.name == "remoteok"
    assert path.name == "20260815T080000Z.json"

    saved = HealthRecord.model_validate_json(path.read_text(encoding="utf-8"))
    assert saved.jobs_found == 10
    assert saved.status == "success"


def test_multiple_runs_produce_multiple_files(tmp_path):
    record1 = HealthRecord(
        source="remoteok", status="success", duration_seconds=1.0,
        timestamp=datetime(2026, 8, 15, 8, 0, 0, tzinfo=timezone.utc),
    )
    record2 = HealthRecord(
        source="remoteok", status="failed", duration_seconds=0.5, error="boom",
        timestamp=datetime(2026, 8, 15, 9, 0, 0, tzinfo=timezone.utc),
    )

    write_health_record(record1, root=tmp_path)
    write_health_record(record2, root=tmp_path)

    files = list((tmp_path / "remoteok").glob("*.json"))
    assert len(files) == 2

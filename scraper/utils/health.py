"""Per-run health records for each scraper, kept for future trend analysis.

Layout:
    storage/health/<source_name>/<YYYYMMDDTHHMMSSZ>.json
"""
from datetime import datetime
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from scraper.utils.atomic import atomic_write_text

DEFAULT_HEALTH_ROOT = Path("storage/health")


class HealthRecord(BaseModel):
    """A single run's outcome for one scraper."""

    source: str
    source_type: str = "job_board"
    company: Optional[str] = None
    status: str  # "success" | "failed"
    jobs_found: int = 0
    new_jobs: int = 0
    duplicates: int = 0
    validation_failures: int = 0
    requests_total: int = 0
    requests_failed: int = 0
    retries_total: int = 0
    response_bytes_total: int = 0
    duration_seconds: float
    timestamp: datetime
    error: Optional[str] = None


def write_health_record(record: HealthRecord, root: Optional[Path] = None) -> Path:
    """Persist a health record, one JSON file per run so history accumulates."""
    root = root or DEFAULT_HEALTH_ROOT
    target_dir = root / record.source
    if record.company:
        target_dir = target_dir / record.company
    filename = record.timestamp.strftime("%Y%m%dT%H%M%SZ") + ".json"
    return atomic_write_text(target_dir / filename, record.model_dump_json(indent=2))

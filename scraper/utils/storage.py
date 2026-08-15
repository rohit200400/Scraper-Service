"""Persist scraped job postings as raw JSONL files on the local filesystem.

Layout:
    storage/raw/YYYY-MM-DD/<source_name>/jobs.jsonl

JSON Lines (one job object per line) is used instead of a single JSON array
so files can be streamed/appended without loading the whole day's output
into memory. Each call appends its jobs to the day's file and rewrites it
atomically, so multiple runs on the same day accumulate rather than
clobber one another.
"""
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional

from config.settings import get_settings
from scraper.models.job_posting import JobPosting
from scraper.utils.atomic import atomic_write_text


def save_jobs(
    jobs: List[JobPosting],
    source_name: str,
    base_dir: Optional[Path] = None,
    run_date: Optional[date] = None,
) -> Path:
    """Append jobs to storage/raw/<date>/<source_name>/jobs.jsonl atomically."""
    if not source_name or not source_name.strip():
        raise ValueError("source_name must not be blank")

    settings = get_settings()
    root = Path(base_dir) if base_dir is not None else settings.storage_root
    day = run_date or datetime.now().date()

    target_dir = root / day.strftime("%Y-%m-%d") / source_name
    file_path = target_dir / "jobs.jsonl"

    existing = file_path.read_text(encoding="utf-8") if file_path.exists() else ""
    content = existing
    if jobs:
        if content and not content.endswith("\n"):
            content += "\n"
        content += "\n".join(job.model_dump_json() for job in jobs) + "\n"

    return atomic_write_text(file_path, content)

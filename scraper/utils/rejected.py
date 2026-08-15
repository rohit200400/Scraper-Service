"""Persist records that failed validation, together with their rejection reason.

Layout:
    storage/rejected/YYYY-MM-DD/<source_name>/rejected.jsonl
"""
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from scraper.utils.atomic import atomic_write_text

DEFAULT_REJECTED_ROOT = Path("storage/rejected")


def save_rejected_records(
    source_name: str,
    records: List[Dict[str, Any]],
    base_dir: Optional[Path] = None,
    run_date: Optional[date] = None,
) -> Path:
    """Append rejected records (each with a "reason" and "record") to a JSONL file."""
    root = Path(base_dir) if base_dir is not None else DEFAULT_REJECTED_ROOT
    day = run_date or datetime.now().date()
    target_dir = root / day.strftime("%Y-%m-%d") / source_name
    file_path = target_dir / "rejected.jsonl"

    existing = file_path.read_text(encoding="utf-8") if file_path.exists() else ""
    content = existing
    if content and not content.endswith("\n"):
        content += "\n"
    for record in records:
        # default=str handles HttpUrl/datetime objects that may appear in raw kwargs.
        content += json.dumps(record, default=str, ensure_ascii=False) + "\n"

    return atomic_write_text(file_path, content)

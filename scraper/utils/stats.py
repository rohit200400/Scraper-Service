"""Daily per-source scraper statistics, for reporting and trend analysis.

Layout:
    storage/stats/YYYY-MM-DD/<source_name>.json
"""
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from scraper.utils.atomic import atomic_write_text

DEFAULT_STATS_ROOT = Path("storage/stats")


class ScraperStats(BaseModel):
    """A snapshot of one source's scraping activity for a given day."""

    source: str
    date: str
    jobs_scraped: int = 0
    new_jobs: int = 0
    duplicates: int = 0
    validation_failures: int = 0
    runtime_seconds: float = 0.0
    status: str = "success"


class StatsService:
    """Writes and reads per-source, per-day statistics snapshots."""

    def __init__(self, root: Optional[Path] = None):
        self.root = root or DEFAULT_STATS_ROOT

    def _path(self, source: str, run_date: date) -> Path:
        return self.root / run_date.strftime("%Y-%m-%d") / f"{source}.json"

    def record(self, stats: ScraperStats, run_date: Optional[date] = None) -> Path:
        run_date = run_date or datetime.now(timezone.utc).date()
        return atomic_write_text(self._path(stats.source, run_date), stats.model_dump_json(indent=2))

    def load(self, source: str, run_date: date) -> Optional[ScraperStats]:
        path = self._path(source, run_date)
        if not path.exists():
            return None
        return ScraperStats.model_validate_json(path.read_text(encoding="utf-8"))

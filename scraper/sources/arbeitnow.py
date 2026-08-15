"""Arbeitnow source: consumes the public Arbeitnow job board API.

https://www.arbeitnow.com/api/job-board-api returns paginated JSON with a
"data" array of job postings. No authentication required.
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from scraper.base.base_scraper import BaseScraper
from scraper.base.registry import register_scraper
from scraper.models.job_posting import JobPosting


@register_scraper
class ArbeitnowScraper(BaseScraper):
    """Scraper for the Arbeitnow public job board API."""

    name = "arbeitnow"
    API_URL = "https://www.arbeitnow.com/api/job-board-api"

    def fetch_jobs(self) -> List[JobPosting]:
        response = self._request(self.API_URL)
        raw_data = response.json()
        entries = raw_data.get("data", [])

        jobs: List[JobPosting] = []
        for entry in entries:
            job = self._parse_job(entry)
            if job is not None:
                jobs.append(job)
        return jobs

    def _parse_job(self, entry: Dict[str, Any]) -> Optional[JobPosting]:
        return self._build_job(
            source=self.name,
            title=entry.get("title", "Unknown"),
            company=entry.get("company_name", "Unknown"),
            location=entry.get("location") or ("Remote" if entry.get("remote") else "Not specified"),
            salary=None,
            job_url=entry.get("url"),
            description=entry.get("description"),
            skills=entry.get("tags") or [],
            posted_date=self._parse_date(entry.get("created_at")),
        )

    @staticmethod
    def _parse_date(value: Optional[int]):
        if not value:
            return None
        try:
            return datetime.fromtimestamp(int(value), tz=timezone.utc)
        except (ValueError, OverflowError, OSError):
            return None

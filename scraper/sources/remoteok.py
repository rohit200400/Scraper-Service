"""RemoteOK source: consumes the public RemoteOK JSON feed.

https://remoteok.com/api returns a JSON array whose first element is a
"legal notice" object (not a job), followed by job entries.
"""
from typing import Any, Dict, List, Optional

from dateutil import parser as date_parser
from pydantic import ValidationError

from scraper.base.base_scraper import BaseScraper
from scraper.base.registry import register_scraper
from scraper.models.job_posting import JobPosting
from scraper.utils.logger import logger


@register_scraper
class RemoteOKScraper(BaseScraper):
    """Scraper for the RemoteOK public job feed."""

    name = "remoteok"
    API_URL = "https://remoteok.com/api"

    def fetch_jobs(self) -> List[JobPosting]:
        response = self._request(self.API_URL)
        raw_data = response.json()

        jobs: List[JobPosting] = []
        for entry in raw_data:
            if not isinstance(entry, dict) or "position" not in entry:
                # Skips the legal notice entry and any malformed rows.
                continue
            try:
                jobs.append(self._parse_job(entry))
            except ValidationError as exc:
                logger.bind(source=self.name, job_id=entry.get("id")).warning(
                    f"skipping_invalid_job error={exc}"
                )
        return jobs

    def _parse_job(self, entry: Dict[str, Any]) -> JobPosting:
        job_url = entry.get("url") or f"https://remoteok.com{entry.get('slug', '')}"
        return JobPosting(
            source=self.name,
            title=entry.get("position", "Unknown"),
            company=entry.get("company", "Unknown"),
            location=entry.get("location") or "Remote",
            salary=self._parse_salary(entry),
            job_url=job_url,
            description=entry.get("description"),
            skills=entry.get("tags") or [],
            posted_date=self._parse_date(entry.get("date")),
        )

    @staticmethod
    def _parse_date(value: Optional[str]):
        if not value:
            return None
        try:
            return date_parser.parse(value)
        except (ValueError, OverflowError):
            return None

    @staticmethod
    def _parse_salary(entry: Dict[str, Any]) -> Optional[str]:
        salary_min = entry.get("salary_min")
        salary_max = entry.get("salary_max")
        if salary_min and salary_max:
            return f"${salary_min:,} - ${salary_max:,}"
        return None

"""Remotive source: a public, no-auth-required job board API, used here as a
lightweight demo/development source in addition to RemoteOK.

https://remotive.com/api/remote-jobs
"""
from typing import Any, Dict, List, Optional

from dateutil import parser as date_parser

from scraper.base.base_scraper import BaseScraper
from scraper.base.registry import register_scraper
from scraper.models.job_posting import JobPosting


@register_scraper
class RemotiveScraper(BaseScraper):
    """Scraper for the Remotive public job feed."""

    name = "remotive"
    API_URL = "https://remotive.com/api/remote-jobs"

    def fetch_jobs(self) -> List[JobPosting]:
        response = self._request(self.API_URL)
        raw_data = response.json()
        raw_jobs = raw_data.get("jobs", [])

        jobs: List[JobPosting] = []
        for entry in raw_jobs:
            job = self._parse_job(entry)
            if job is not None:
                jobs.append(job)
        return jobs

    def _parse_job(self, entry: Dict[str, Any]) -> Optional[JobPosting]:
        return self._build_job(
            source=self.name,
            title=entry.get("title", "Unknown"),
            company=entry.get("company_name", "Unknown"),
            location=entry.get("candidate_required_location") or "Remote",
            salary=entry.get("salary") or None,
            job_url=entry.get("url"),
            description=entry.get("description"),
            skills=entry.get("tags") or [],
            posted_date=self._parse_date(entry.get("publication_date")),
        )

    @staticmethod
    def _parse_date(value: Optional[str]):
        if not value:
            return None
        try:
            return date_parser.parse(value)
        except (ValueError, OverflowError):
            return None


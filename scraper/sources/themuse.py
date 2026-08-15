"""The Muse source: consumes the public The Muse jobs API.

https://www.themuse.com/api/public/jobs returns paginated JSON with a
"results" array of job postings. No authentication required.
"""
from typing import Any, Dict, List, Optional

from dateutil import parser as date_parser

from scraper.base.base_scraper import BaseScraper
from scraper.base.registry import register_scraper
from scraper.models.job_posting import JobPosting


@register_scraper
class TheMuseScraper(BaseScraper):
    """Scraper for The Muse public jobs API."""

    name = "themuse"
    API_URL = "https://www.themuse.com/api/public/jobs"

    def fetch_jobs(self) -> List[JobPosting]:
        response = self._request(self.API_URL, params={"page": 0})
        raw_data = response.json()
        entries = raw_data.get("results", [])

        jobs: List[JobPosting] = []
        for entry in entries:
            job = self._parse_job(entry)
            if job is not None:
                jobs.append(job)
        return jobs

    def _parse_job(self, entry: Dict[str, Any]) -> Optional[JobPosting]:
        locations = entry.get("locations") or []
        location = locations[0].get("name") if locations and isinstance(locations[0], dict) else None
        company = (entry.get("company") or {}).get("name", "Unknown")
        job_url = (entry.get("refs") or {}).get("landing_page")
        tags = [tag.get("name") for tag in (entry.get("tags") or []) if isinstance(tag, dict) and tag.get("name")]

        return self._build_job(
            source=self.name,
            title=entry.get("name", "Unknown"),
            company=company,
            location=location or "Not specified",
            salary=None,
            job_url=job_url,
            description=entry.get("contents"),
            skills=tags,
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

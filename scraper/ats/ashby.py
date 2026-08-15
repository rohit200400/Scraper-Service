"""Generic Ashby ATS collector."""
from typing import Any, Dict, List, Optional

from dateutil import parser as date_parser

from scraper.ats.base import BaseATSCollector
from scraper.models.job_posting import JobPosting


class AshbyATSCollector(BaseATSCollector):
    name = "ashby"
    API_URL_TEMPLATE = "https://api.ashbyhq.com/posting-api/job-board/{organization}"

    def __init__(self, *, organization: Optional[str] = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.organization = organization or self.company_config.get("organization") or self.company_id

    def fetch_raw_jobs(self) -> List[Dict[str, Any]]:
        response = self._request(self.API_URL_TEMPLATE.format(organization=self.organization))
        data = response.json()
        entries = data.get("jobs", [])
        return entries if isinstance(entries, list) else []

    def normalize_job(self, raw_job: Dict[str, Any]) -> Optional[JobPosting]:
        location = raw_job.get("location")
        if isinstance(location, dict):
            location = location.get("name")
        return self._build_job(
            title=raw_job.get("title", "Unknown"),
            company=self.company_name,
            location=location or "Not specified",
            salary=None,
            job_url=raw_job.get("jobUrl") or raw_job.get("applyUrl"),
            description=raw_job.get("descriptionHtml") or raw_job.get("descriptionPlain"),
            skills=[],
            posted_date=self._parse_date(raw_job.get("publishedDate")),
        )

    @staticmethod
    def _parse_date(value: Optional[str]):
        if not value:
            return None
        try:
            return date_parser.parse(value)
        except (ValueError, OverflowError):
            return None
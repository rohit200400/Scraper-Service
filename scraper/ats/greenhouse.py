"""Configuration-driven Greenhouse ATS collector."""
from typing import Any, Dict, List, Optional

from dateutil import parser as date_parser

from scraper.ats.base import BaseATSCollector
from scraper.models.job_posting import JobPosting


class GreenhouseATSCollector(BaseATSCollector):
    name = "greenhouse"
    API_URL_TEMPLATE = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"

    def __init__(self, *, board_token: Optional[str] = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.board_token = board_token or self.company_config.get("board_token") or self.company_id

    def fetch_raw_jobs(self) -> List[Dict[str, Any]]:
        jobs: List[Dict[str, Any]] = []
        page = 1
        while True:
            response = self._request(
                self.API_URL_TEMPLATE.format(token=self.board_token),
                params={"content": "true", "page": page},
            )
            entries = response.json().get("jobs", [])
            if not entries:
                break
            jobs.extend(entries)
            page += 1
            if page > self.company_config.get("max_pages", 50):
                break
        return jobs

    def normalize_job(self, raw_job: Dict[str, Any]) -> Optional[JobPosting]:
        location = (raw_job.get("location") or {}).get("name")
        return self._build_job(
            title=raw_job.get("title", "Unknown"),
            company=self.company_name or self.board_token.replace("-", " ").title(),
            location=location or "Not specified",
            salary=None,
            job_url=raw_job.get("absolute_url"),
            description=raw_job.get("content"),
            skills=[],
            posted_date=self._parse_date(raw_job.get("updated_at")),
        )

    @staticmethod
    def _parse_date(value: Optional[str]):
        if not value:
            return None
        try:
            return date_parser.parse(value)
        except (ValueError, OverflowError):
            return None
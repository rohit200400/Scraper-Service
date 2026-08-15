"""Configuration-driven Lever ATS collector."""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from scraper.ats.base import BaseATSCollector
from scraper.models.job_posting import JobPosting


class LeverATSCollector(BaseATSCollector):
    name = "lever"
    API_URL_TEMPLATE = "https://api.lever.co/v0/postings/{slug}"

    def __init__(self, *, company_slug: Optional[str] = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.company_slug = company_slug or self.company_config.get("company_slug") or self.company_id

    def fetch_raw_jobs(self) -> List[Dict[str, Any]]:
        response = self._request(self.API_URL_TEMPLATE.format(slug=self.company_slug), params={"mode": "json"})
        entries = response.json()
        return entries if isinstance(entries, list) else []

    def normalize_job(self, raw_job: Dict[str, Any]) -> Optional[JobPosting]:
        categories = raw_job.get("categories") or {}
        return self._build_job(
            title=raw_job.get("text", "Unknown"),
            company=self.company_name or self.company_slug.replace("-", " ").title(),
            location=categories.get("location") or "Not specified",
            salary=None,
            job_url=raw_job.get("hostedUrl"),
            description=raw_job.get("descriptionPlain"),
            skills=raw_job.get("tags") or [],
            posted_date=self._parse_date(raw_job.get("createdAt")),
        )

    @staticmethod
    def _parse_date(value: Optional[int]):
        if not value:
            return None
        try:
            return datetime.fromtimestamp(int(value) / 1000, tz=timezone.utc)
        except (ValueError, OverflowError, OSError):
            return None
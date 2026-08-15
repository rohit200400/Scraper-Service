"""Generic Workday collector driven by company configuration.

Workday deployments vary substantially by tenant. This collector therefore
expects config to provide an `api_url` plus optional payload keys instead of
hardcoding company-specific scrapers.
"""
from typing import Any, Dict, List, Optional

from dateutil import parser as date_parser

from scraper.ats.base import BaseATSCollector
from scraper.models.job_posting import JobPosting
from scraper.utils.logger import logger


class WorkdayATSCollector(BaseATSCollector):
    name = "workday"

    def fetch_raw_jobs(self) -> List[Dict[str, Any]]:
        api_url = self.company_config.get("api_url")
        if not api_url:
            logger.bind(source=self.name, company=self.company_id).warning("workday_api_url_missing")
            return []
        response = self._request(api_url, params=self.company_config.get("params"))
        data = response.json()
        jobs_key = self.company_config.get("jobs_key", "jobPostings")
        entries = data.get(jobs_key, data if isinstance(data, list) else [])
        return entries if isinstance(entries, list) else []

    def normalize_job(self, raw_job: Dict[str, Any]) -> Optional[JobPosting]:
        title = self._first_present(raw_job, "title", "jobTitle", "externalPath") or "Unknown"
        url = self._first_present(raw_job, "externalUrl", "jobUrl", "url")
        if not url and self.company_config.get("job_url_template") and raw_job.get("externalPath"):
            url = self.company_config["job_url_template"].format(external_path=raw_job["externalPath"])
        return self._build_job(
            title=title,
            company=self.company_name,
            location=self._first_present(raw_job, "location", "locationsText", "primaryLocation") or "Not specified",
            salary=None,
            job_url=url,
            description=self._first_present(raw_job, "description", "jobDescription"),
            skills=[],
            posted_date=self._parse_date(self._first_present(raw_job, "postedOn", "startDate", "postedDate")),
        )

    @staticmethod
    def _parse_date(value: Optional[str]):
        if not value:
            return None
        try:
            return date_parser.parse(value)
        except (ValueError, OverflowError):
            return None
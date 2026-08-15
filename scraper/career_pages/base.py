"""Base classes for company career-page collection."""
from abc import abstractmethod
from typing import Any, Dict, List, Optional

from scraper.base.base_scraper import BaseScraper
from scraper.models.job_posting import JobPosting


class BaseCareerPageCollector(BaseScraper):
    """Base collector for one company's direct careers page."""

    source_type = "career_page"
    name = "career_page"

    def __init__(
        self,
        *,
        company_id: str,
        company_name: str,
        careers_url: Optional[str] = None,
        company_config: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(company_id=company_id, company_name=company_name, **kwargs)
        self.careers_url = careers_url
        self.company_config = company_config or {}

    def fetch_jobs(self) -> List[JobPosting]:
        raw_jobs = self.fetch_raw_jobs()
        jobs: List[JobPosting] = []
        for raw_job in raw_jobs:
            job = self.normalize_job(raw_job)
            if job is not None:
                jobs.append(job)
        return jobs

    @abstractmethod
    def fetch_raw_jobs(self) -> List[Dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def normalize_job(self, raw_job: Dict[str, Any]) -> Optional[JobPosting]:
        raise NotImplementedError
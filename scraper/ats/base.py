"""Base classes for configuration-driven ATS collection."""
from abc import abstractmethod
from typing import Any, Dict, List, Optional

import requests

from scraper.base.base_scraper import BaseScraper
from scraper.models.job_posting import JobPosting
from scraper.utils.logger import logger


class BaseATSCollector(BaseScraper):
    """Base collector for one company on one ATS provider."""

    source_type = "ats"

    def __init__(
        self,
        *,
        company_id: str,
        company_name: str,
        company_config: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(company_id=company_id, company_name=company_name, **kwargs)
        self.company_config = company_config or {}

    def fetch_jobs(self) -> List[JobPosting]:
        try:
            raw_jobs = self.fetch_raw_jobs()
        except requests.exceptions.RequestException as exc:
            status_code = exc.response.status_code if getattr(exc, "response", None) is not None else None
            logger.bind(source=self.name, company=self.company_id, status_code=status_code).warning(
                "ats_fetch_skipped"
            )
            return []
        jobs: List[JobPosting] = []
        for raw_job in raw_jobs:
            job = self.normalize_job(raw_job)
            if job is not None:
                jobs.append(job)
        return jobs

    @abstractmethod
    def fetch_raw_jobs(self) -> List[Dict[str, Any]]:
        """Fetch raw ATS job records for this collector's company."""
        raise NotImplementedError

    @abstractmethod
    def normalize_job(self, raw_job: Dict[str, Any]) -> Optional[JobPosting]:
        """Normalize one raw ATS job record into JobPosting via _build_job()."""
        raise NotImplementedError

    @staticmethod
    def _first_present(raw: Dict[str, Any], *keys: str) -> Any:
        for key in keys:
            value = raw.get(key)
            if value not in (None, ""):
                return value
        return None
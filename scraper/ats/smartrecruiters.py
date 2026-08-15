"""Generic SmartRecruiters ATS collector."""
from typing import Any, Dict, List, Optional

from dateutil import parser as date_parser

from scraper.ats.base import BaseATSCollector
from scraper.models.job_posting import JobPosting
from scraper.utils.logger import logger
from scraper.utils.pagination_guard import PaginationGuard, validate_pagination_total


class SmartRecruitersATSCollector(BaseATSCollector):
    name = "smartrecruiters"
    API_URL_TEMPLATE = "https://api.smartrecruiters.com/v1/companies/{company}/postings"
    
    # Pagination limits (guards against infinite loops and memory exhaustion)
    MAX_PAGES = 500
    MAX_RECORDS = 100_000

    def __init__(self, *, company_identifier: Optional[str] = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.company_identifier = company_identifier or self.company_config.get("company_identifier") or self.company_id

    def fetch_raw_jobs(self) -> List[Dict[str, Any]]:
        """Fetch raw job postings with pagination safety guards."""
        jobs: List[Dict[str, Any]] = []
        guard = PaginationGuard(max_pages=self.MAX_PAGES, max_records=self.MAX_RECORDS)
        
        offset = 0
        limit = int(self.company_config.get("limit", 100))
        page = 1
        
        while True:
            try:
                guard.should_continue_pagination(page, len(jobs))
            except Exception as e:
                logger.bind(
                    source=self.name,
                    company=self.company_id,
                    error=str(e),
                    page=page,
                ).warning("pagination_limit_exceeded")
                break
            
            try:
                response = self._request(
                    self.API_URL_TEMPLATE.format(company=self.company_identifier),
                    params={"limit": limit, "offset": offset},
                )
                data = response.json()
            except Exception as e:
                logger.bind(
                    source=self.name,
                    company=self.company_id,
                    error=str(e),
                    page=page,
                    offset=offset,
                ).warning("smartrecruiters_fetch_failed")
                break
            
            entries = data.get("content", [])
            
            # Check if we should stop pagination (empty page)
            if guard.check_empty_response(len(entries), page):
                break
            
            jobs.extend(entries)
            
            # Validate totalFound for safety
            try:
                total_found = validate_pagination_total(data.get("totalFound"))
                if total_found is not None and offset + limit >= total_found:
                    # We've fetched all records
                    break
            except ValueError as e:
                logger.bind(
                    source=self.name,
                    company=self.company_id,
                    error=str(e),
                    total_found=data.get("totalFound"),
                ).warning("invalid_total_found")
                # Continue pagination anyway, but with guard in place
            
            offset += limit
            page += 1
        
        logger.bind(
            source=self.name,
            company=self.company_id,
            pages=page - 1,
            total_records=len(jobs),
        ).info("smartrecruiters_pagination_complete")
        
        return jobs

    def normalize_job(self, raw_job: Dict[str, Any]) -> Optional[JobPosting]:
        location = raw_job.get("location")
        if isinstance(location, dict):
            location = location.get("fullLocation") or location.get("city")
        return self._build_job(
            title=raw_job.get("name", "Unknown"),
            company=self.company_name,
            location=location or "Not specified",
            salary=None,
            job_url=raw_job.get("ref") or raw_job.get("applyUrl"),
            description=raw_job.get("jobAd", {}).get("sections", {}).get("jobDescription")
            if isinstance(raw_job.get("jobAd"), dict)
            else None,
            skills=[],
            posted_date=self._parse_date(raw_job.get("releasedDate")),
        )

    @staticmethod
    def _parse_date(value: Optional[str]):
        if not value:
            return None
        try:
            return date_parser.parse(value)
        except (ValueError, OverflowError):
            return None
"""Lever source: consumes public per-company Lever job board APIs.

Lever (https://api.lever.co) hosts one job board per company rather than a
single aggregated feed, so this scraper fetches a configurable list of
company slugs and merges their postings. A failure on one company is logged
and skipped rather than failing the whole source.
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests

from scraper.base.base_scraper import BaseScraper
from scraper.base.registry import register_scraper
from scraper.models.job_posting import JobPosting
from scraper.utils.logger import logger

DEFAULT_COMPANY_SLUGS = ["netflix", "figma"]


@register_scraper
class LeverScraper(BaseScraper):
    """Scraper for public Lever job boards across one or more companies."""

    name = "lever"
    source_type = "ats"
    API_URL_TEMPLATE = "https://api.lever.co/v0/postings/{company}"

    def __init__(self, company_slugs: Optional[List[str]] = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.company_slugs = company_slugs or DEFAULT_COMPANY_SLUGS

    def fetch_jobs(self) -> List[JobPosting]:
        jobs: List[JobPosting] = []
        for slug in self.company_slugs:
            try:
                jobs.extend(self._fetch_company(slug))
            except requests.exceptions.HTTPError as exc:
                status_code = exc.response.status_code if exc.response is not None else None
                if status_code == 404:
                    logger.bind(source=self.name, company=slug, status_code=status_code).warning(
                        "company_board_not_found"
                    )
                    continue
                logger.bind(source=self.name, company=slug).opt(exception=True).warning(
                    "company_fetch_failed"
                )
            except Exception:  # noqa: BLE001 - one bad company must not fail the whole source
                logger.bind(source=self.name, company=slug).opt(exception=True).warning(
                    "company_fetch_failed"
                )
        return jobs

    def _fetch_company(self, slug: str) -> List[JobPosting]:
        url = self.API_URL_TEMPLATE.format(company=slug)
        response = self._request(url, params={"mode": "json"})
        entries = response.json()

        jobs: List[JobPosting] = []
        for entry in entries:
            job = self._parse_job(entry, slug)
            if job is not None:
                jobs.append(job)
        return jobs

    def _parse_job(self, entry: Dict[str, Any], slug: str) -> Optional[JobPosting]:
        categories = entry.get("categories") or {}
        return self._build_job(
            source=self.name,
            title=entry.get("text", "Unknown"),
            company=slug.replace("-", " ").title(),
            location=categories.get("location") or "Not specified",
            salary=None,
            job_url=entry.get("hostedUrl"),
            description=entry.get("descriptionPlain"),
            skills=entry.get("tags") or [],
            posted_date=self._parse_date(entry.get("createdAt")),
        )

    @staticmethod
    def _parse_date(value: Optional[int]):
        if not value:
            return None
        try:
            return datetime.fromtimestamp(int(value) / 1000, tz=timezone.utc)
        except (ValueError, OverflowError, OSError):
            return None

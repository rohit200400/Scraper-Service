"""Greenhouse source: consumes public per-company Greenhouse job board APIs.

Greenhouse (https://boards-api.greenhouse.io) hosts one job board per company
rather than a single aggregated feed, so this scraper fetches a configurable
list of company "board tokens" and merges their postings. A failure on one
board is logged and skipped rather than failing the whole source.
"""
from typing import Any, Dict, List, Optional

from dateutil import parser as date_parser

from scraper.base.base_scraper import BaseScraper
from scraper.base.registry import register_scraper
from scraper.models.job_posting import JobPosting
from scraper.utils.logger import logger

DEFAULT_BOARD_TOKENS = ["gitlab", "stripe", "airbnb"]


@register_scraper
class GreenhouseScraper(BaseScraper):
    """Scraper for public Greenhouse job boards across one or more companies."""

    name = "greenhouse"
    source_type = "ats"
    API_URL_TEMPLATE = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"

    def __init__(self, board_tokens: Optional[List[str]] = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.board_tokens = board_tokens or DEFAULT_BOARD_TOKENS

    def fetch_jobs(self) -> List[JobPosting]:
        jobs: List[JobPosting] = []
        for token in self.board_tokens:
            try:
                jobs.extend(self._fetch_board(token))
            except Exception:  # noqa: BLE001 - one bad board must not fail the whole source
                logger.bind(source=self.name, board_token=token).opt(exception=True).warning(
                    "board_fetch_failed"
                )
        return jobs

    def _fetch_board(self, token: str) -> List[JobPosting]:
        url = self.API_URL_TEMPLATE.format(token=token)
        response = self._request(url, params={"content": "true"})
        raw_data = response.json()
        entries = raw_data.get("jobs", [])

        jobs: List[JobPosting] = []
        for entry in entries:
            job = self._parse_job(entry, token)
            if job is not None:
                jobs.append(job)
        return jobs

    def _parse_job(self, entry: Dict[str, Any], token: str) -> Optional[JobPosting]:
        location = (entry.get("location") or {}).get("name")
        return self._build_job(
            source=self.name,
            title=entry.get("title", "Unknown"),
            company=token.replace("-", " ").title(),
            location=location or "Not specified",
            salary=None,
            job_url=entry.get("absolute_url"),
            description=entry.get("content"),
            skills=[],
            posted_date=self._parse_date(entry.get("updated_at")),
        )

    @staticmethod
    def _parse_date(value: Optional[str]):
        if not value:
            return None
        try:
            return date_parser.parse(value)
        except (ValueError, OverflowError):
            return None

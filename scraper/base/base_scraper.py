"""Reusable scraper interface shared by every job source.

Provides:
- a configured `requests.Session` with a custom User-Agent
- retrying, timeout-aware HTTP GET via tenacity
- a `run()` template method that handles logging, timing, graceful failure
  and persistence, so a single source failing never crashes the whole run.
"""
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

import requests
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from config.settings import get_settings
from scraper.models.job_posting import JobPosting
from scraper.utils.dedup import filter_new_jobs, load_seen_hashes, update_seen_hashes
from scraper.utils.logger import logger
from scraper.utils.storage import save_jobs


class ScraperError(Exception):
    """Raised for scraper-specific failures that should be logged, not fatal."""


class BaseScraper(ABC):
    """Abstract base class every job-source scraper must implement."""

    #: Short, filesystem-safe identifier used for logging and storage paths.
    name: str = "base"

    def __init__(
        self,
        request_timeout: Optional[int] = None,
        max_retries: Optional[int] = None,
    ) -> None:
        self.settings = get_settings()
        # Per-source overrides (e.g. from config/sources.yaml) fall back to global defaults.
        self.request_timeout = request_timeout if request_timeout is not None else self.settings.request_timeout
        self.max_retries = max_retries if max_retries is not None else self.settings.max_retries
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": self.settings.user_agent,
                "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
            }
        )

    def _request(self, url: str, params: Optional[Dict[str, Any]] = None) -> requests.Response:
        """GET a URL with timeout handling and exponential-backoff retries."""

        @retry(
            stop=stop_after_attempt(max(self.max_retries, 1)),
            wait=wait_exponential(multiplier=1, min=1, max=10),
            retry=retry_if_exception_type(requests.exceptions.RequestException),
            reraise=True,
        )
        def _do_request() -> requests.Response:
            response = self.session.get(url, params=params, timeout=self.request_timeout)
            response.raise_for_status()
            return response

        return _do_request()

    @abstractmethod
    def fetch_jobs(self) -> List[JobPosting]:
        """Fetch and parse job postings from the source. Must be implemented per-source."""
        raise NotImplementedError

    def run(self) -> List[JobPosting]:
        """Execute the scraper end-to-end without letting failures propagate."""
        log = logger.bind(source=self.name)
        log.info("scraper_started")
        start = time.monotonic()

        try:
            jobs = self.fetch_jobs()
        except Exception as exc:  # noqa: BLE001 - a single source must never crash the run
            elapsed = round(time.monotonic() - start, 2)
            log.bind(elapsed_seconds=elapsed).error(f"scraper_failed error={exc!r}")
            return []

        elapsed = round(time.monotonic() - start, 2)
        log.bind(jobs_found=len(jobs), elapsed_seconds=elapsed).info("scraper_completed")

        if jobs:
            seen_hashes = load_seen_hashes(self.name)
            new_jobs = filter_new_jobs(jobs, seen_hashes)
            log.bind(new_jobs=len(new_jobs), duplicate_jobs=len(jobs) - len(new_jobs)).info(
                "dedup_completed"
            )
            if new_jobs:
                try:
                    path = save_jobs(new_jobs, self.name)
                    update_seen_hashes(self.name, new_jobs, seen_hashes)
                    log.bind(path=str(path)).info("jobs_saved")
                except Exception as exc:  # noqa: BLE001 - storage failure shouldn't crash the run
                    log.error(f"storage_failed error={exc!r}")

        return jobs

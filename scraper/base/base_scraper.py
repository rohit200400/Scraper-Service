"""Reusable scraper interface shared by every job source.

Provides:
- a configured `requests.Session` with a custom User-Agent
- retrying, timeout-aware, size-limited HTTP GET via tenacity
- a validation pipeline that routes invalid records to storage/rejected/
- a `run()` template method that handles logging, timing, dedup, health and
  stats recording, and graceful failure, so a single source failing never
  crashes the whole run.
"""
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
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
from scraper.utils.health import HealthRecord, write_health_record
from scraper.utils.logger import logger
from scraper.utils.rejected import save_rejected_records
from scraper.utils.stats import ScraperStats, StatsService
from scraper.utils.storage import save_jobs
from scraper.utils.validation import build_job_posting


class ScraperError(Exception):
    """Raised for scraper-specific failures that should be logged, not fatal."""


class ResponseTooLargeError(ScraperError):
    """Raised when a response's Content-Length exceeds the configured limit."""


class BaseScraper(ABC):
    """Abstract base class every job-source scraper must implement."""

    #: Short, filesystem-safe identifier used for logging and storage paths.
    name: str = "base"

    def __init__(
        self,
        request_timeout: Optional[int] = None,
        max_retries: Optional[int] = None,
        max_response_bytes: Optional[int] = None,
        storage_root: Optional[Path] = None,
        dedup_root: Optional[Path] = None,
        rejected_root: Optional[Path] = None,
        health_root: Optional[Path] = None,
        stats_root: Optional[Path] = None,
    ) -> None:
        self.settings = get_settings()
        # Per-source overrides (e.g. from config/sources.yaml) fall back to global defaults.
        self.request_timeout = request_timeout if request_timeout is not None else self.settings.request_timeout
        self.max_retries = max_retries if max_retries is not None else self.settings.max_retries
        self.max_response_bytes = (
            max_response_bytes if max_response_bytes is not None else self.settings.max_response_bytes
        )
        # Storage location overrides, primarily useful for test isolation.
        self.storage_root = storage_root
        self.dedup_root = dedup_root
        self.rejected_root = rejected_root
        self.health_root = health_root
        self.stats_root = stats_root

        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": self.settings.user_agent,
                "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
            }
        )
        self._rejected_records: List[Dict[str, Any]] = []

    def _request(self, url: str, params: Optional[Dict[str, Any]] = None) -> requests.Response:
        """GET a URL with timeout handling, exponential-backoff retries, and a size cap."""

        @retry(
            stop=stop_after_attempt(max(self.max_retries, 1)),
            wait=wait_exponential(multiplier=1, min=1, max=10),
            retry=retry_if_exception_type(requests.exceptions.RequestException),
            reraise=True,
        )
        def _do_request() -> requests.Response:
            response = self.session.get(url, params=params, timeout=self.request_timeout, stream=True)
            response.raise_for_status()
            self._enforce_response_size_limit(response)
            return response

        return _do_request()

    def _enforce_response_size_limit(self, response: requests.Response) -> None:
        content_length = response.headers.get("Content-Length")
        if content_length is None:
            return
        try:
            size = int(content_length)
        except ValueError:
            return
        if size > self.max_response_bytes:
            response.close()
            raise ResponseTooLargeError(
                f"response too large: {size} bytes exceeds limit of {self.max_response_bytes} bytes"
            )

    def _build_job(self, **kwargs: Any) -> Optional[JobPosting]:
        """Validate raw job fields and return a JobPosting, or None if rejected.

        Rejected records are collected on `self._rejected_records` with a
        machine-readable reason and are persisted by `run()` at the end of
        the scrape.
        """
        job, reason = build_job_posting(kwargs)
        if reason:
            self._rejected_records.append({"reason": reason, "record": kwargs})
            logger.bind(source=self.name).warning(f"validation_failed reason={reason}")
            return None
        return job

    @abstractmethod
    def fetch_jobs(self) -> List[JobPosting]:
        """Fetch and parse job postings from the source. Must be implemented per-source."""
        raise NotImplementedError

    def run(self) -> List[JobPosting]:
        """Execute the scraper end-to-end without letting failures propagate."""
        log = logger.bind(source=self.name)
        log.info("scraper_started")
        self._rejected_records = []
        start = time.monotonic()
        timestamp = datetime.now(timezone.utc)

        try:
            jobs = self.fetch_jobs()
        except Exception as exc:  # noqa: BLE001 - a single source must never crash the run
            elapsed = round(time.monotonic() - start, 2)
            log.bind(elapsed_seconds=elapsed).opt(exception=True).error("scraper_failed")
            self._record_health(
                status="failed", jobs_found=0, new_jobs=0, duplicates=0,
                elapsed=elapsed, timestamp=timestamp, error=str(exc),
            )
            self._record_stats(status="failed", jobs_scraped=0, new_jobs=0, duplicates=0, runtime=elapsed)
            return []

        elapsed = round(time.monotonic() - start, 2)
        log.bind(jobs_found=len(jobs), elapsed_seconds=elapsed).info("scraper_completed")

        new_jobs: List[JobPosting] = []
        duplicates = 0
        if jobs:
            seen_hashes = load_seen_hashes(self.name, root=self.dedup_root)
            new_jobs = filter_new_jobs(jobs, seen_hashes)
            duplicates = len(jobs) - len(new_jobs)
            log.bind(new_jobs=len(new_jobs), duplicate_jobs=duplicates).info("dedup_completed")

            if new_jobs:
                try:
                    path = save_jobs(new_jobs, self.name, base_dir=self.storage_root)
                    update_seen_hashes(self.name, new_jobs, seen_hashes, root=self.dedup_root)
                    log.bind(path=str(path)).info("jobs_saved")
                except Exception:  # noqa: BLE001 - storage failure shouldn't crash the run
                    log.opt(exception=True).error("storage_failed")

        if self._rejected_records:
            try:
                path = save_rejected_records(self.name, self._rejected_records, base_dir=self.rejected_root)
                log.bind(count=len(self._rejected_records), path=str(path)).warning("rejected_records_saved")
            except Exception:  # noqa: BLE001 - rejected-record persistence shouldn't crash the run
                log.opt(exception=True).error("rejected_records_save_failed")

        self._record_health(
            status="success", jobs_found=len(jobs), new_jobs=len(new_jobs), duplicates=duplicates,
            elapsed=elapsed, timestamp=timestamp,
        )
        self._record_stats(
            status="success", jobs_scraped=len(jobs), new_jobs=len(new_jobs),
            duplicates=duplicates, runtime=elapsed,
        )

        return jobs

    def _record_health(
        self,
        *,
        status: str,
        jobs_found: int,
        new_jobs: int,
        duplicates: int,
        elapsed: float,
        timestamp: datetime,
        error: Optional[str] = None,
    ) -> None:
        try:
            record = HealthRecord(
                source=self.name,
                status=status,
                jobs_found=jobs_found,
                new_jobs=new_jobs,
                duplicates=duplicates,
                validation_failures=len(self._rejected_records),
                duration_seconds=elapsed,
                timestamp=timestamp,
                error=error,
            )
            write_health_record(record, root=self.health_root)
        except Exception:  # noqa: BLE001 - health recording must never crash the run
            logger.bind(source=self.name).opt(exception=True).error("health_record_failed")

    def _record_stats(
        self, *, status: str, jobs_scraped: int, new_jobs: int, duplicates: int, runtime: float
    ) -> None:
        try:
            stats = ScraperStats(
                source=self.name,
                date=datetime.now(timezone.utc).date().isoformat(),
                jobs_scraped=jobs_scraped,
                new_jobs=new_jobs,
                duplicates=duplicates,
                validation_failures=len(self._rejected_records),
                runtime_seconds=runtime,
                status=status,
            )
            StatsService(root=self.stats_root).record(stats)
        except Exception:  # noqa: BLE001 - stats recording must never crash the run
            logger.bind(source=self.name).opt(exception=True).error("stats_record_failed")

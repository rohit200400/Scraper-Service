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
    source_type: str = "job_board"

    def __init__(
        self,
        request_timeout: Optional[int] = None,
        max_retries: Optional[int] = None,
        max_response_bytes: Optional[int] = None,
        company_id: Optional[str] = None,
        company_name: Optional[str] = None,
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
        self.company_id = company_id
        self.company_name = company_name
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
        self._run_metrics: Dict[str, float] = {
            "requests_total": 0,
            "requests_failed": 0,
            "retries_total": 0,
            "response_bytes_total": 0,
            "request_duration_seconds": 0.0,
        }

    @property
    def storage_name(self) -> str:
        """Filesystem key for persisted data; company collectors nest under source/company."""
        if self.company_id:
            return f"{self.name}/{self.company_id}"
        return self.name

    def _request(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> requests.Response:
        """GET a URL with timeout handling, exponential-backoff retries, and a size cap."""

        attempts = {"count": 0}

        @retry(
            stop=stop_after_attempt(max(self.max_retries, 1)),
            wait=wait_exponential(multiplier=1, min=1, max=10),
            retry=retry_if_exception_type(requests.exceptions.RequestException),
            reraise=True,
        )
        def _do_request() -> requests.Response:
            attempts["count"] += 1
            if attempts["count"] > 1:
                self._run_metrics["retries_total"] += 1

            started = time.monotonic()
            self._run_metrics["requests_total"] += 1

            try:
                response = self.session.get(
                    url, params=params, headers=headers, timeout=self.request_timeout, stream=True
                )
                response.raise_for_status()
                self._enforce_response_size_limit(response)

                content_length = response.headers.get("Content-Length")
                if content_length is not None:
                    try:
                        self._run_metrics["response_bytes_total"] += max(int(content_length), 0)
                    except ValueError:
                        pass

                return response
            except Exception:
                self._run_metrics["requests_failed"] += 1
                raise
            finally:
                self._run_metrics["request_duration_seconds"] += time.monotonic() - started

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
        kwargs.setdefault("source", self.name)
        kwargs.setdefault("source_type", self.source_type)
        if self.company_id:
            kwargs.setdefault("company_id", self.company_id)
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
        log = logger.bind(source=self.name, source_type=self.source_type, company=self.company_id)
        log.info("scraper_started")
        self._rejected_records = []
        self._run_metrics = {
            "requests_total": 0,
            "requests_failed": 0,
            "retries_total": 0,
            "response_bytes_total": 0,
            "request_duration_seconds": 0.0,
        }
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
        storage_succeeded = True
        
        if jobs:
            try:
                seen_hashes = load_seen_hashes(self.storage_name, root=self.dedup_root)
            except Exception as e:
                log.bind(error=str(e)).warning("dedup_load_failed")
                seen_hashes = set()  # Continue with empty dedup (conservative approach)
            
            new_jobs = filter_new_jobs(jobs, seen_hashes)
            duplicates = len(jobs) - len(new_jobs)
            log.bind(new_jobs=len(new_jobs), duplicate_jobs=duplicates).info("dedup_completed")

            if new_jobs:
                try:
                    # CRITICAL: Storage MUST succeed before dedup update
                    path = save_jobs(new_jobs, self.storage_name, base_dir=self.storage_root)
                    log.bind(path=str(path), count=len(new_jobs)).info("jobs_saved")
                    storage_succeeded = True
                    
                    # ONLY update dedup if storage succeeded
                    try:
                        update_seen_hashes(self.storage_name, new_jobs, seen_hashes, root=self.dedup_root)
                    except Exception as e:
                        log.bind(error=str(e)).error("dedup_update_failed")
                        # Dedup failure is severe - affects next run's deduplication
                        # But don't crash the run
                        
                except Exception as e:  # noqa: BLE001
                    log.bind(error=str(e)).opt(exception=True).error("storage_failed")
                    # Storage failure: jobs were not persisted
                    # Do NOT update dedup (safety first)
                    storage_succeeded = False

        if self._rejected_records:
            try:
                path = save_rejected_records(self.storage_name, self._rejected_records, base_dir=self.rejected_root)
                log.bind(count=len(self._rejected_records), path=str(path)).warning("rejected_records_saved")
            except Exception:  # noqa: BLE001 - rejected-record persistence shouldn't crash the run
                log.opt(exception=True).error("rejected_records_save_failed")

        # If storage failed, mark the run as failed to alert the user
        if new_jobs and not storage_succeeded:
            status = "failed"
            error_msg = "Storage failed - jobs were not persisted"
        else:
            status = "success"
            error_msg = None

        self._record_health(
            status=status,
            jobs_found=len(jobs),
            new_jobs=len(new_jobs) if storage_succeeded else 0,
            duplicates=duplicates,
            elapsed=elapsed,
            timestamp=timestamp,
            error=error_msg,
        )
        self._record_stats(
            status=status,
            jobs_scraped=len(jobs),
            new_jobs=len(new_jobs) if storage_succeeded else 0,
            duplicates=duplicates,
            runtime=elapsed,
        )

        return jobs if storage_succeeded else []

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
                source_type=self.source_type,
                company=self.company_id,
                status=status,
                jobs_found=jobs_found,
                new_jobs=new_jobs,
                duplicates=duplicates,
                validation_failures=len(self._rejected_records),
                requests_total=int(self._run_metrics["requests_total"]),
                requests_failed=int(self._run_metrics["requests_failed"]),
                retries_total=int(self._run_metrics["retries_total"]),
                response_bytes_total=int(self._run_metrics["response_bytes_total"]),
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
                source_type=self.source_type,
                company=self.company_id,
                date=datetime.now(timezone.utc).date().isoformat(),
                jobs_scraped=jobs_scraped,
                new_jobs=new_jobs,
                duplicates=duplicates,
                validation_failures=len(self._rejected_records),
                runtime_seconds=runtime,
                status=status,
                requests_total=int(self._run_metrics["requests_total"]),
                requests_failed=int(self._run_metrics["requests_failed"]),
                retries_total=int(self._run_metrics["retries_total"]),
                response_bytes_total=int(self._run_metrics["response_bytes_total"]),
            )
            StatsService(root=self.stats_root).record(stats)
        except Exception:  # noqa: BLE001 - stats recording must never crash the run
            logger.bind(source=self.name).opt(exception=True).error("stats_record_failed")

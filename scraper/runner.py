"""Concurrent execution of multiple scrapers with a bounded worker pool."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List

from scraper.base.base_scraper import BaseScraper
from scraper.models.job_posting import JobPosting
from scraper.utils.logger import logger


def run_scrapers_concurrently(
    scrapers: List[BaseScraper], max_workers: int = 5
) -> Dict[str, List[JobPosting]]:
    """Run every scraper's `run()` concurrently, keyed by source or source/company.

    `BaseScraper.run()` already isolates failures internally and returns an
    empty list on error, but the except-block here guards against a task
    crashing outside that contract (e.g. a buggy subclass) so one bad
    source can never take down the whole batch or the executor.
    """
    results: Dict[str, List[JobPosting]] = {}
    if not scrapers:
        return results

    with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
        future_to_name = {pool.submit(scraper.run): _result_key(scraper) for scraper in scrapers}
        for future in as_completed(future_to_name):
            name = future_to_name[future]
            try:
                results[name] = future.result()
            except Exception:  # noqa: BLE001 - a task failure must not affect other sources
                logger.bind(source=name).opt(exception=True).error("scraper_task_failed")
                results[name] = []
    return results


def _result_key(scraper: BaseScraper) -> str:
    company_id = getattr(scraper, "company_id", None)
    if company_id:
        return f"{scraper.name}/{company_id}"
    return scraper.name

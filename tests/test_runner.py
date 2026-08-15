import time

from scraper.base.base_scraper import BaseScraper
from scraper.runner import run_scrapers_concurrently


class FakeScraper(BaseScraper):
    """A lightweight stand-in that skips BaseScraper's network setup."""

    def __init__(self, name, jobs=None, delay=0.0, raise_error=False, company_id=None):
        self.name = name
        self.company_id = company_id
        self._jobs = jobs or []
        self._delay = delay
        self._raise_error = raise_error

    def fetch_jobs(self):
        return self._jobs

    def run(self):
        time.sleep(self._delay)
        if self._raise_error:
            raise RuntimeError("boom")
        return self._jobs


def test_run_scrapers_concurrently_collects_results_by_name():
    scrapers = [FakeScraper("a", jobs=[1, 2]), FakeScraper("b", jobs=[1])]

    results = run_scrapers_concurrently(scrapers, max_workers=2)

    assert results == {"a": [1, 2], "b": [1]}


def test_run_scrapers_concurrently_uses_company_aware_keys():
    scrapers = [
        FakeScraper("greenhouse", jobs=["source-level"]),
        FakeScraper("greenhouse", jobs=["databricks"], company_id="databricks"),
        FakeScraper("greenhouse", jobs=["snowflake"], company_id="snowflake"),
    ]

    results = run_scrapers_concurrently(scrapers, max_workers=3)

    assert results == {
        "greenhouse": ["source-level"],
        "greenhouse/databricks": ["databricks"],
        "greenhouse/snowflake": ["snowflake"],
    }


def test_run_scrapers_concurrently_isolates_failures():
    scrapers = [FakeScraper("good", jobs=[1]), FakeScraper("bad", raise_error=True)]

    results = run_scrapers_concurrently(scrapers, max_workers=2)

    assert results["good"] == [1]
    assert results["bad"] == []


def test_run_scrapers_concurrently_runs_in_parallel_not_sequentially():
    scrapers = [FakeScraper(f"s{i}", delay=0.2) for i in range(4)]

    start = time.monotonic()
    run_scrapers_concurrently(scrapers, max_workers=4)
    elapsed = time.monotonic() - start

    # Sequential execution would take >= 0.8s; concurrent should be well under that.
    assert elapsed < 0.6


def test_run_scrapers_concurrently_handles_empty_list():
    assert run_scrapers_concurrently([], max_workers=3) == {}


def test_run_scrapers_concurrently_respects_low_worker_count():
    scrapers = [FakeScraper(f"s{i}", jobs=[i]) for i in range(5)]

    results = run_scrapers_concurrently(scrapers, max_workers=1)

    assert results == {f"s{i}": [i] for i in range(5)}

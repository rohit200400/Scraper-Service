from scraper.base.base_scraper import BaseScraper
from scraper.models.job_posting import JobPosting
from scraper.utils.stats import StatsService


class _FakeScraper(BaseScraper):
    name = "dummy_run_test"

    def __init__(self, jobs=None, raise_error=False, **kwargs):
        super().__init__(**kwargs)
        self._jobs = jobs or []
        self._raise_error = raise_error

    def fetch_jobs(self):
        if self._raise_error:
            raise RuntimeError("boom")
        return self._jobs


def _job(title="Engineer", company="Acme", url="https://example.com/job/1"):
    return JobPosting(
        source="dummy_run_test",
        title=title,
        company=company,
        location="Remote",
        job_url=url,
    )


def test_run_writes_health_and_stats_on_success(tmp_path):
    scraper = _FakeScraper(
        jobs=[_job()],
        storage_root=tmp_path / "raw",
        dedup_root=tmp_path / "dedup",
        rejected_root=tmp_path / "rejected",
        health_root=tmp_path / "health",
        stats_root=tmp_path / "stats",
    )

    jobs = scraper.run()

    assert len(jobs) == 1
    health_files = list((tmp_path / "health" / "dummy_run_test").glob("*.json"))
    assert len(health_files) == 1

    stats_service = StatsService(root=tmp_path / "stats")
    stats = stats_service.load("dummy_run_test", jobs[0].scraped_at.date())
    assert stats is not None
    assert stats.status == "success"
    assert stats.new_jobs == 1


def test_run_writes_failed_health_on_exception(tmp_path):
    scraper = _FakeScraper(
        raise_error=True,
        health_root=tmp_path / "health",
        stats_root=tmp_path / "stats",
    )

    jobs = scraper.run()

    assert jobs == []
    health_files = list((tmp_path / "health" / "dummy_run_test").glob("*.json"))
    assert len(health_files) == 1
    content = health_files[0].read_text(encoding="utf-8")
    assert '"status":"failed"' in content.replace(" ", "")


def test_run_deduplicates_across_runs(tmp_path):
    job = _job()
    kwargs = dict(
        storage_root=tmp_path / "raw",
        dedup_root=tmp_path / "dedup",
        rejected_root=tmp_path / "rejected",
        health_root=tmp_path / "health",
        stats_root=tmp_path / "stats",
    )

    first = _FakeScraper(jobs=[job], **kwargs)
    first.run()

    second = _FakeScraper(jobs=[job], **kwargs)
    result = second.run()

    # The job is returned both times (raw fetch result) but only saved once.
    assert len(result) == 1
    stats = StatsService(root=tmp_path / "stats").load("dummy_run_test", job.scraped_at.date())
    assert stats.new_jobs == 0
    assert stats.duplicates == 1


def test_run_saves_rejected_records(tmp_path):
    class _RejectingScraper(BaseScraper):
        name = "dummy_run_test"

        def fetch_jobs(self):
            # Attempt to build an invalid job; _build_job records the rejection.
            self._build_job(
                source=self.name, title="", company="Acme", location="Remote", job_url="https://x.com/1"
            )
            return []

    scraper = _RejectingScraper(
        storage_root=tmp_path / "raw",
        dedup_root=tmp_path / "dedup",
        rejected_root=tmp_path / "rejected",
        health_root=tmp_path / "health",
        stats_root=tmp_path / "stats",
    )

    scraper.run()

    rejected_files = list((tmp_path / "rejected").rglob("rejected.jsonl"))
    assert len(rejected_files) == 1

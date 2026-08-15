from datetime import date

from scraper.utils.stats import ScraperStats, StatsService


def test_record_and_load_roundtrip(tmp_path):
    service = StatsService(root=tmp_path)
    stats = ScraperStats(
        source="arbeitnow",
        date="2026-08-15",
        jobs_scraped=300,
        new_jobs=120,
        duplicates=180,
        validation_failures=4,
        runtime_seconds=2.3,
    )

    path = service.record(stats, run_date=date(2026, 8, 15))
    assert path.exists()

    loaded = service.load("arbeitnow", date(2026, 8, 15))
    assert loaded is not None
    assert loaded.jobs_scraped == 300
    assert loaded.new_jobs == 120


def test_load_returns_none_when_missing(tmp_path):
    service = StatsService(root=tmp_path)
    assert service.load("arbeitnow", date(2026, 8, 15)) is None


def test_record_overwrites_same_day(tmp_path):
    service = StatsService(root=tmp_path)
    run_date = date(2026, 8, 15)

    service.record(ScraperStats(source="arbeitnow", date="2026-08-15", jobs_scraped=100), run_date=run_date)
    service.record(ScraperStats(source="arbeitnow", date="2026-08-15", jobs_scraped=200), run_date=run_date)

    loaded = service.load("arbeitnow", run_date)
    assert loaded.jobs_scraped == 200

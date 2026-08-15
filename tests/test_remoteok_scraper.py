from unittest.mock import MagicMock

from scraper.sources.remoteok import RemoteOKScraper


def _mock_response(json_data):
    response = MagicMock()
    response.json.return_value = json_data
    response.raise_for_status.return_value = None
    return response


def test_fetch_jobs_parses_valid_entries_and_skips_invalid(monkeypatch, remoteok_raw_feed):
    scraper = RemoteOKScraper()
    monkeypatch.setattr(scraper, "_request", lambda *a, **k: _mock_response(remoteok_raw_feed))

    jobs = scraper.fetch_jobs()

    # legal notice + blank-title entry are both skipped; only 1 valid job remains
    assert len(jobs) == 1
    job = jobs[0]
    assert job.title == "Backend Engineer"
    assert job.company == "Acme Corp"
    assert job.source == "remoteok"
    assert "python" in job.skills
    assert job.salary == "$100,000 - $140,000"
    assert len(job.job_hash) == 64


def test_fetch_jobs_returns_empty_list_on_empty_feed(monkeypatch):
    scraper = RemoteOKScraper()
    monkeypatch.setattr(scraper, "_request", lambda *a, **k: _mock_response([]))

    assert scraper.fetch_jobs() == []


def test_run_does_not_raise_when_fetch_jobs_fails(monkeypatch):
    scraper = RemoteOKScraper()

    def _raise(*args, **kwargs):
        raise ConnectionError("boom")

    monkeypatch.setattr(scraper, "fetch_jobs", _raise)

    # run() must swallow the failure and return an empty list, never raise
    assert scraper.run() == []

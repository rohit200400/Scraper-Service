from unittest.mock import MagicMock

from scraper.sources.remotive import RemotiveScraper


def _mock_response(json_data):
    response = MagicMock()
    response.json.return_value = json_data
    response.raise_for_status.return_value = None
    response.headers = {}
    return response


def test_fetch_jobs_parses_valid_entries_and_skips_invalid(monkeypatch):
    scraper = RemotiveScraper()
    raw_feed = {
        "jobs": [
            {
                "title": "Backend Engineer",
                "company_name": "Acme Corp",
                "candidate_required_location": "Worldwide",
                "salary": "$100,000 - $140,000",
                "url": "https://remotive.com/remote-jobs/1",
                "description": "Build our backend.",
                "tags": ["python", "django"],
                "publication_date": "2026-08-01T00:00:00Z",
            },
            {
                "title": "Ghost Role",
                "company_name": "Unknown",  # placeholder company -> rejected
                "url": "https://remotive.com/remote-jobs/2",
            },
        ]
    }
    monkeypatch.setattr(scraper, "_request", lambda *a, **k: _mock_response(raw_feed))

    jobs = scraper.fetch_jobs()

    assert len(jobs) == 1
    job = jobs[0]
    assert job.title == "Backend Engineer"
    assert job.company == "Acme Corp"
    assert job.source == "remotive"
    assert "python" in job.skills
    assert len(scraper._rejected_records) == 1
    assert scraper._rejected_records[0]["reason"] == "invalid_company"


def test_fetch_jobs_returns_empty_list_on_empty_feed(monkeypatch):
    scraper = RemotiveScraper()
    monkeypatch.setattr(scraper, "_request", lambda *a, **k: _mock_response({"jobs": []}))

    assert scraper.fetch_jobs() == []


def test_missing_location_falls_back_to_remote(monkeypatch):
    scraper = RemotiveScraper()
    raw_feed = {
        "jobs": [
            {
                "title": "Data Analyst",
                "company_name": "Acme Corp",
                "candidate_required_location": "",
                "url": "https://remotive.com/remote-jobs/3",
            }
        ]
    }
    monkeypatch.setattr(scraper, "_request", lambda *a, **k: _mock_response(raw_feed))

    jobs = scraper.fetch_jobs()
    assert len(jobs) == 1
    assert jobs[0].location == "Remote"


def test_run_does_not_raise_when_fetch_jobs_fails(monkeypatch, tmp_path):
    scraper = RemotiveScraper(health_root=tmp_path / "health", stats_root=tmp_path / "stats")

    def _raise(*args, **kwargs):
        raise ConnectionError("boom")

    monkeypatch.setattr(scraper, "fetch_jobs", _raise)

    assert scraper.run() == []

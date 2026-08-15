from unittest.mock import MagicMock

from scraper.sources.arbeitnow import ArbeitnowScraper


def _mock_response(json_data):
    response = MagicMock()
    response.json.return_value = json_data
    response.raise_for_status.return_value = None
    response.headers = {}
    return response


def test_fetch_jobs_parses_valid_entries(monkeypatch):
    scraper = ArbeitnowScraper()
    raw_feed = {
        "data": [
            {
                "slug": "backend-engineer-123",
                "company_name": "Acme Corp",
                "title": "Backend Engineer",
                "description": "Build our backend.",
                "remote": True,
                "url": "https://www.arbeitnow.com/jobs/companies/acme/backend-engineer-123",
                "tags": ["python", "django"],
                "location": "Berlin, Germany",
                "created_at": 1700000000,
            },
            {
                "slug": "invalid-entry",
                "company_name": "Unknown",  # placeholder company -> rejected
                "title": "Ghost Role",
                "url": "https://www.arbeitnow.com/jobs/companies/x/ghost",
                "location": "Remote",
                "created_at": 1700000000,
            },
        ]
    }
    monkeypatch.setattr(scraper, "_request", lambda *a, **k: _mock_response(raw_feed))

    jobs = scraper.fetch_jobs()

    assert len(jobs) == 1
    job = jobs[0]
    assert job.title == "Backend Engineer"
    assert job.company == "Acme Corp"
    assert job.source == "arbeitnow"
    assert "python" in job.skills
    assert len(scraper._rejected_records) == 1
    assert scraper._rejected_records[0]["reason"] == "invalid_company"


def test_fetch_jobs_returns_empty_list_on_empty_feed(monkeypatch):
    scraper = ArbeitnowScraper()
    monkeypatch.setattr(scraper, "_request", lambda *a, **k: _mock_response({"data": []}))

    assert scraper.fetch_jobs() == []


def test_remote_location_fallback(monkeypatch):
    scraper = ArbeitnowScraper()
    raw_feed = {
        "data": [
            {
                "company_name": "Acme Corp",
                "title": "Remote Engineer",
                "url": "https://www.arbeitnow.com/jobs/companies/acme/remote-engineer",
                "remote": True,
                "location": "",
                "created_at": 1700000000,
            }
        ]
    }
    monkeypatch.setattr(scraper, "_request", lambda *a, **k: _mock_response(raw_feed))

    jobs = scraper.fetch_jobs()
    assert len(jobs) == 1
    assert jobs[0].location == "Remote"

from unittest.mock import MagicMock

from scraper.sources.themuse import TheMuseScraper


def _mock_response(json_data):
    response = MagicMock()
    response.json.return_value = json_data
    response.raise_for_status.return_value = None
    response.headers = {}
    return response


def test_fetch_jobs_parses_valid_entries(monkeypatch):
    scraper = TheMuseScraper()
    raw_feed = {
        "results": [
            {
                "name": "Software Engineer",
                "company": {"name": "Acme Corp"},
                "locations": [{"name": "Remote"}],
                "contents": "<p>description</p>",
                "tags": [{"name": "python"}, {"name": "aws"}],
                "publication_date": "2026-08-01T00:00:00Z",
                "refs": {"landing_page": "https://www.themuse.com/jobs/acme/software-engineer"},
            },
            {
                "name": "",  # blank title -> rejected
                "company": {"name": "Acme Corp"},
                "refs": {"landing_page": "https://www.themuse.com/jobs/acme/bad"},
            },
        ]
    }
    monkeypatch.setattr(scraper, "_request", lambda *a, **k: _mock_response(raw_feed))

    jobs = scraper.fetch_jobs()

    assert len(jobs) == 1
    job = jobs[0]
    assert job.title == "Software Engineer"
    assert job.company == "Acme Corp"
    assert job.location == "Remote"
    assert "python" in job.skills
    assert len(scraper._rejected_records) == 1


def test_fetch_jobs_returns_empty_list_on_empty_feed(monkeypatch):
    scraper = TheMuseScraper()
    monkeypatch.setattr(scraper, "_request", lambda *a, **k: _mock_response({"results": []}))

    assert scraper.fetch_jobs() == []


def test_missing_location_falls_back(monkeypatch):
    scraper = TheMuseScraper()
    raw_feed = {
        "results": [
            {
                "name": "Data Analyst",
                "company": {"name": "Acme Corp"},
                "locations": [],
                "refs": {"landing_page": "https://www.themuse.com/jobs/acme/data-analyst"},
            }
        ]
    }
    monkeypatch.setattr(scraper, "_request", lambda *a, **k: _mock_response(raw_feed))

    jobs = scraper.fetch_jobs()
    assert len(jobs) == 1
    assert jobs[0].location == "Not specified"

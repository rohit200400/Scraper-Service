from unittest.mock import MagicMock

from scraper.sources.greenhouse import GreenhouseScraper


def _mock_response(json_data):
    response = MagicMock()
    response.json.return_value = json_data
    response.raise_for_status.return_value = None
    response.headers = {}
    return response


def test_fetch_jobs_merges_multiple_boards(monkeypatch):
    scraper = GreenhouseScraper(board_tokens=["acme", "globex"])

    responses = {
        "https://boards-api.greenhouse.io/v1/boards/acme/jobs": _mock_response(
            {
                "jobs": [
                    {
                        "title": "Engineer",
                        "location": {"name": "Remote"},
                        "absolute_url": "https://boards.greenhouse.io/acme/jobs/1",
                        "content": "<p>desc</p>",
                        "updated_at": "2026-08-01T00:00:00Z",
                    }
                ]
            }
        ),
        "https://boards-api.greenhouse.io/v1/boards/globex/jobs": _mock_response(
            {
                "jobs": [
                    {
                        "title": "Designer",
                        "location": {"name": "London"},
                        "absolute_url": "https://boards.greenhouse.io/globex/jobs/2",
                        "content": "<p>desc</p>",
                        "updated_at": "2026-08-01T00:00:00Z",
                    }
                ]
            }
        ),
    }
    monkeypatch.setattr(scraper, "_request", lambda url, **k: responses[url])

    jobs = scraper.fetch_jobs()

    assert len(jobs) == 2
    companies = {job.company for job in jobs}
    assert companies == {"Acme", "Globex"}


def test_one_board_failure_does_not_stop_others(monkeypatch):
    scraper = GreenhouseScraper(board_tokens=["good", "bad"])

    def fake_request(url, **kwargs):
        if "bad" in url:
            raise ConnectionError("boom")
        return _mock_response(
            {
                "jobs": [
                    {
                        "title": "Engineer",
                        "location": {"name": "Remote"},
                        "absolute_url": "https://boards.greenhouse.io/good/jobs/1",
                        "content": "desc",
                        "updated_at": "2026-08-01T00:00:00Z",
                    }
                ]
            }
        )

    monkeypatch.setattr(scraper, "_request", fake_request)

    jobs = scraper.fetch_jobs()
    assert len(jobs) == 1
    assert jobs[0].company == "Good"

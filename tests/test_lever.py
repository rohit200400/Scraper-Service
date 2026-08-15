from unittest.mock import MagicMock

from scraper.sources.lever import LeverScraper


def _mock_response(json_data):
    response = MagicMock()
    response.json.return_value = json_data
    response.raise_for_status.return_value = None
    response.headers = {}
    return response


def test_fetch_jobs_merges_multiple_companies(monkeypatch):
    scraper = LeverScraper(company_slugs=["acme", "globex"])

    responses = {
        "https://api.lever.co/v0/postings/acme": _mock_response(
            [
                {
                    "text": "Engineer",
                    "categories": {"location": "Remote"},
                    "hostedUrl": "https://jobs.lever.co/acme/1",
                    "descriptionPlain": "desc",
                    "createdAt": 1700000000000,
                    "tags": ["python"],
                }
            ]
        ),
        "https://api.lever.co/v0/postings/globex": _mock_response(
            [
                {
                    "text": "Designer",
                    "categories": {"location": "London"},
                    "hostedUrl": "https://jobs.lever.co/globex/2",
                    "descriptionPlain": "desc",
                    "createdAt": 1700000000000,
                }
            ]
        ),
    }
    monkeypatch.setattr(scraper, "_request", lambda url, **k: responses[url])

    jobs = scraper.fetch_jobs()

    assert len(jobs) == 2
    companies = {job.company for job in jobs}
    assert companies == {"Acme", "Globex"}


def test_one_company_failure_does_not_stop_others(monkeypatch):
    scraper = LeverScraper(company_slugs=["good", "bad"])

    def fake_request(url, **kwargs):
        if "bad" in url:
            raise ConnectionError("boom")
        return _mock_response(
            [
                {
                    "text": "Engineer",
                    "categories": {"location": "Remote"},
                    "hostedUrl": "https://jobs.lever.co/good/1",
                    "descriptionPlain": "desc",
                    "createdAt": 1700000000000,
                }
            ]
        )

    monkeypatch.setattr(scraper, "_request", fake_request)

    jobs = scraper.fetch_jobs()
    assert len(jobs) == 1
    assert jobs[0].company == "Good"

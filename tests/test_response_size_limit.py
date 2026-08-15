from unittest.mock import MagicMock

import pytest

from scraper.base.base_scraper import BaseScraper, ResponseTooLargeError
from scraper.models.job_posting import JobPosting


class _DummyScraper(BaseScraper):
    name = "dummy_size_test"

    def fetch_jobs(self):
        return []


def test_request_rejects_oversized_response(monkeypatch):
    scraper = _DummyScraper(max_response_bytes=100)

    response = MagicMock()
    response.headers = {"Content-Length": "1000"}
    response.raise_for_status.return_value = None
    monkeypatch.setattr(scraper.session, "get", lambda *a, **k: response)

    with pytest.raises(ResponseTooLargeError):
        scraper._request("https://example.com/feed")

    response.close.assert_called_once()


def test_request_allows_response_within_limit(monkeypatch):
    scraper = _DummyScraper(max_response_bytes=1000)

    response = MagicMock()
    response.headers = {"Content-Length": "100"}
    response.raise_for_status.return_value = None
    monkeypatch.setattr(scraper.session, "get", lambda *a, **k: response)

    result = scraper._request("https://example.com/feed")
    assert result is response


def test_request_allows_response_without_content_length(monkeypatch):
    scraper = _DummyScraper(max_response_bytes=100)

    response = MagicMock()
    response.headers = {}
    response.raise_for_status.return_value = None
    monkeypatch.setattr(scraper.session, "get", lambda *a, **k: response)

    result = scraper._request("https://example.com/feed")
    assert result is response

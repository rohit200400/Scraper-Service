import pytest

from scraper.utils.url_security import is_allowed_url, validate_url_scheme


@pytest.mark.parametrize("url", ["http://example.com/job", "https://example.com/job"])
def test_allowed_schemes_pass(url):
    assert is_allowed_url(url) is True
    assert validate_url_scheme(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/job",
        "mailto:someone@example.com",
        "javascript:alert(1)",
    ],
)
def test_disallowed_schemes_rejected(url):
    assert is_allowed_url(url) is False
    with pytest.raises(ValueError):
        validate_url_scheme(url)

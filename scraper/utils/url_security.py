"""Centralized URL scheme validation (defense against SSRF / unsafe schemes)."""
from urllib.parse import urlparse

ALLOWED_URL_SCHEMES = frozenset({"http", "https"})


def is_allowed_url(url: str) -> bool:
    """Return True if `url`'s scheme is in the allow-list (http/https only)."""
    try:
        scheme = urlparse(str(url)).scheme.lower()
    except (ValueError, AttributeError):
        return False
    return scheme in ALLOWED_URL_SCHEMES


def validate_url_scheme(url: str) -> str:
    """Raise ValueError if `url`'s scheme isn't http/https; otherwise return it unchanged."""
    if not is_allowed_url(url):
        raise ValueError(f"unsupported or unsafe URL scheme: {url!r}")
    return url

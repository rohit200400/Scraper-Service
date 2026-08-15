"""URL normalization for consistent deduplication.

Normalizes URLs by removing tracking parameters and query strings that don't
affect the actual job posting content.
"""
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse
from typing import Optional


# Query parameters to strip (tracking, analytics, etc.)
_TRACKING_PARAMS = {
    # UTM parameters
    "utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term",
    # GA parameters
    "ga_source", "gclid", "fbclid", "ttclid", "msclkid",
    # Other tracking
    "ref", "referrer", "source", "ref_source", "tracking",
    "click_id", "utm", "src", "placement", "redir",
}


def normalize_url(url: str) -> str:
    """Normalize a URL by removing tracking parameters.
    
    Removes:
    - utm_* parameters (Google Analytics)
    - gclid, fbclid, etc. (Click tracking)
    - other common tracking parameters
    - fragments (#)
    
    Keeps:
    - Scheme (http/https)
    - Domain
    - Path
    - Query parameters relevant to job content
    
    Args:
        url: The URL to normalize
        
    Returns:
        The normalized URL
    """
    if not url or not isinstance(url, str):
        return url
    
    try:
        parsed = urlparse(url.strip())
    except Exception:
        # If parsing fails, return original
        return url
    
    # Parse query parameters
    query_params = parse_qs(parsed.query, keep_blank_values=False)
    
    # Remove tracking parameters
    cleaned_params = {
        key: values
        for key, values in query_params.items()
        if key.lower() not in _TRACKING_PARAMS
    }
    
    # Rebuild query string
    # parse_qs returns lists of values, flatten them
    flat_params = {}
    for key, values in cleaned_params.items():
        if values:
            flat_params[key] = values[0] if len(values) == 1 else values
    
    new_query = urlencode(flat_params, doseq=True)
    
    # Rebuild URL without fragment and with cleaned query
    # Fragment (#) is never relevant for job postings
    normalized = urlunparse((
        parsed.scheme,
        parsed.netloc,
        parsed.path,
        parsed.params,
        new_query,
        ""  # No fragment
    ))
    
    return normalized.rstrip("?")  # Remove trailing ? if no query params


def get_url_for_hashing(url: str) -> str:
    """Get normalized URL suitable for hashing/dedup.
    
    This is a stricter normalization that also:
    - Lowercases the domain
    - Removes trailing slashes
    - Normalizes path
    
    Args:
        url: The URL to normalize
        
    Returns:
        The normalized URL for hashing
    """
    try:
        normalized = normalize_url(url)
        parsed = urlparse(normalized)
        
        # Lowercase the scheme and netloc (domain is case-insensitive)
        scheme = parsed.scheme.lower()
        netloc = parsed.netloc.lower()
        
        # Remove trailing slash from path (but keep single /)
        path = parsed.path.rstrip("/")
        if not path:
            path = "/"
        
        result = urlunparse((
            scheme,
            netloc,
            path,
            parsed.params,
            parsed.query,
            ""  # No fragment
        ))
        
        return result.rstrip("?")
    except Exception:
        # If normalization fails, return original URL
        return url

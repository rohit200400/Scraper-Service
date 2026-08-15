"""Company name normalization for consistent deduplication.

Normalizes company names by removing suffixes and standardizing format.
"""
import re
from typing import Optional


# Common company suffixes to remove
_COMPANY_SUFFIXES = {
    "inc", "incorporated",
    "corp", "corporation", "co.",
    "ltd", "l.t.d.", "l.t.d", "limited",
    "llc", "l.l.c.",
    "llp", "l.l.p.",
    "gmbh",
    "ag",
    "pty", "pty.", "pty ltd",
    "nv", "n.v.",
    "se",
    "sa",
    "plc",
    "inc.",
    "corp.",
    "co", "c.o.",
}

# Suffixes that are more than words (patterns)
_SUFFIX_PATTERNS = [
    r"\s+(inc|incorporated|corp|corporation|co\.|ltd|l\.t\.d\.|l\.t\.d|limited|llc|l\.l\.c\.|llp|l\.l\.p\.)\.$",
    r"\s+(inc|incorporated|corp|corporation|co|ltd|l\.t\.d|limited|llc|l\.l\.c|llp|l\.l\.p)\.?\s*$",
    r"\s+(gmbh|ag|pty|pty\.|pty\s+ltd|nv|n\.v\.|se|sa|plc)\.?\s*$",
]


def normalize_company(company: str) -> str:
    """Normalize a company name for consistent deduplication.

    Performs:
    - Lowercase
    - Strip whitespace
    - Remove common legal suffixes (Inc., Ltd., LLC, etc.)
    - Remove duplicate whitespace
    - Remove leading/trailing punctuation

    Examples:
        "Google Inc." ? "google"
        "Microsoft Corporation" ? "microsoft"
        "Amazon, Inc." ? "amazon"
        "Databricks Inc" ? "databricks"
        "Tesla, Inc" ? "tesla"
        "Stripe Ltd." ? "stripe"

    Args:
        company: The company name to normalize

    Returns:
        The normalized company name
    """
    if not company or not isinstance(company, str):
        return ""

    # Start with lowercase and strip
    normalized = company.strip().lower()

    # Remove commas and periods that are not part of abbreviations
    normalized = re.sub(r",\s*", " ", normalized)  # "company, inc" -> "company inc"

    # Remove common suffixes using patterns (case-insensitive)
    for pattern in _SUFFIX_PATTERNS:
        normalized = re.sub(pattern, "", normalized, flags=re.IGNORECASE)

    # Remove common word-based suffixes
    words = normalized.split()
    while words and words[-1] in _COMPANY_SUFFIXES:
        words.pop()

    # Rejoin and clean up
    normalized = " ".join(words).strip()
    
    # Remove duplicate whitespace
    normalized = re.sub(r"\s+", " ", normalized)
    
    return normalized


def get_company_for_hashing(company: str) -> str:
    """Get normalized company name suitable for hashing/dedup.
    
    This is a strict normalization for use in hash generation.
    
    Args:
        company: The company name to normalize
        
    Returns:
        The normalized company name for hashing
    """
    normalized = normalize_company(company)
    
    # Remove all non-alphanumeric except space
    # This handles edge cases like "C++" becoming "c"
    normalized = re.sub(r"[^a-z0-9\s]", "", normalized)
    
    # Clean up spaces again
    normalized = re.sub(r"\s+", " ", normalized).strip()
    
    return normalized

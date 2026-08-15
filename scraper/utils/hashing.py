"""SHA256-based deduplication hashing for job postings.

Hash generation has been enhanced to use URL and company normalization
for better deduplication accuracy while maintaining backward compatibility.
"""
import hashlib
from typing import Optional

from scraper.utils.normalize_company import get_company_for_hashing
from scraper.utils.normalize_url import get_url_for_hashing


def generate_job_hash(
    title: str,
    company: str,
    job_url: str,
    use_normalized: bool = False,
) -> str:
    """Generate a deterministic SHA256 hash identifying a job posting.

    The hash is built from title + company + job_url (case-insensitive,
    whitespace-trimmed).
    
    When use_normalized=False (default, backward compatibility):
    - Uses original simple normalization
    - Matches existing hashes from before hardening
    
    When use_normalized=True:
    - URL tracking parameters removed
    - Company name normalized (Inc., Ltd., etc. removed)
    - Consistent across variations
    
    Args:
        title: Job title
        company: Company name
        job_url: Job posting URL
        use_normalized: Use enhanced normalization (default: False)
        
    Returns:
        SHA256 hash hex string
        
    Raises:
        ValueError: If required fields are missing
    """
    if not title or not title.strip():
        raise ValueError("title is required to generate a job hash")
    if not company or not company.strip():
        raise ValueError("company is required to generate a job hash")
    if not job_url or not job_url.strip():
        raise ValueError("job_url is required to generate a job hash")

    if use_normalized:
        # Use enhanced normalization for better dedup
        normalized_company = get_company_for_hashing(company)
        normalized_url = get_url_for_hashing(job_url)
        normalized_title = title.strip().lower()
        
        normalized = "|".join([normalized_title, normalized_company, normalized_url])
    else:
        # Original simple normalization (backward compatible)
        normalized = "|".join(
            part.strip().lower() for part in (title, company, job_url)
        )
    
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def generate_legacy_job_hash(title: str, company: str, job_url: str) -> str:
    """Generate a job hash using legacy (pre-v2.0) normalization.
    
    This is for backward compatibility only. New code should use
    generate_job_hash() with use_normalized=False (default).
    
    Args:
        title: Job title
        company: Company name
        job_url: Job posting URL
        
    Returns:
        SHA256 hash hex string (legacy format)
    """
    return generate_job_hash(title, company, job_url, use_normalized=False)

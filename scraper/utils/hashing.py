"""SHA256-based deduplication hashing for job postings."""
import hashlib


def generate_job_hash(title: str, company: str, job_url: str) -> str:
    """Generate a deterministic SHA256 hash identifying a job posting.

    The hash is built from title + company + job_url (case-insensitive,
    whitespace-trimmed) so that the same posting scraped twice - or scraped
    from slightly different HTML whitespace - produces the same hash.
    """
    if not title or not title.strip():
        raise ValueError("title is required to generate a job hash")
    if not company or not company.strip():
        raise ValueError("company is required to generate a job hash")
    if not job_url or not job_url.strip():
        raise ValueError("job_url is required to generate a job hash")

    normalized = "|".join(
        part.strip().lower() for part in (title, company, job_url)
    )
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

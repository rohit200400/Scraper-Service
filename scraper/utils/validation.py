"""Centralized validation pipeline for job postings.

Wraps Pydantic's own field validation (title/company/location required,
company placeholder rejection, URL scheme restriction, description length)
and routes anything that fails to a machine-readable reason code so callers
can persist rejected records instead of silently dropping them.
"""
from typing import Any, Dict, Optional, Tuple

from pydantic import ValidationError

from scraper.models.job_posting import JobPosting


def build_job_posting(raw_kwargs: Dict[str, Any]) -> Tuple[Optional[JobPosting], Optional[str]]:
    """Attempt to construct a JobPosting; return (job, None) or (None, reason)."""
    try:
        return JobPosting(**raw_kwargs), None
    except ValidationError as exc:
        return None, _reason_from_validation_error(exc)


def _reason_from_validation_error(exc: ValidationError) -> str:
    first_error = exc.errors()[0]
    field = first_error["loc"][0] if first_error.get("loc") else "unknown_field"
    return f"invalid_{field}"

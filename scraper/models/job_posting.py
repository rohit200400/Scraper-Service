"""Canonical data model for a scraped job posting."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

from scraper.utils.hashing import generate_job_hash
from scraper.utils.network_security import validate_target_url, SSRFError

MAX_DESCRIPTION_LENGTH = 20_000
_PLACEHOLDER_COMPANY_NAMES = {"unknown", "n/a", "none", ""}
_ALLOWED_SOURCE_TYPES = {"job_board", "ats", "career_page"}


class JobPosting(BaseModel):
    """A single job posting, normalized across all sources."""

    model_config = ConfigDict(str_strip_whitespace=True, validate_assignment=True)

    source: str
    source_type: str = "job_board"
    company_id: Optional[str] = None
    title: str
    company: str
    location: str
    salary: Optional[str] = None
    job_url: HttpUrl
    description: Optional[str] = None
    skills: List[str] = Field(default_factory=list)
    posted_date: Optional[datetime] = None
    scraped_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    job_hash: str = ""

    @field_validator("source", "source_type", "title", "company", "location")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("must not be blank")
        return value

    @field_validator("source_type")
    @classmethod
    def _source_type_supported(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in _ALLOWED_SOURCE_TYPES:
            raise ValueError("source_type must be one of: job_board, ats, career_page")
        return normalized

    @field_validator("company")
    @classmethod
    def _company_not_placeholder(cls, value: str) -> str:
        if value.strip().lower() in _PLACEHOLDER_COMPANY_NAMES:
            raise ValueError("company must not be a placeholder value such as 'Unknown'")
        return value

    @field_validator("job_url")
    @classmethod
    def _restrict_url_scheme(cls, value: HttpUrl) -> HttpUrl:
        # Enhanced SSRF protection: validate target URL
        try:
            validate_target_url(str(value))
        except SSRFError as e:
            raise ValueError(f"URL validation failed (SSRF protection): {e}")
        return value

    @field_validator("description")
    @classmethod
    def _truncate_description(cls, value: Optional[str]) -> Optional[str]:
        if value and len(value) > MAX_DESCRIPTION_LENGTH:
            return value[:MAX_DESCRIPTION_LENGTH]
        return value

    @model_validator(mode="after")
    def _ensure_hash(self) -> "JobPosting":
        # Auto-derive the dedup hash if the caller didn't supply one explicitly.
        # Uses default backward-compatible normalization
        if not self.job_hash:
            self.job_hash = generate_job_hash(
                self.title,
                self.company,
                str(self.job_url)
            )
        return self

"""Canonical data model for a scraped job posting."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

from scraper.utils.hashing import generate_job_hash


class JobPosting(BaseModel):
    """A single job posting, normalized across all sources."""

    model_config = ConfigDict(str_strip_whitespace=True, validate_assignment=True)

    source: str
    title: str
    company: str
    location: Optional[str] = None
    salary: Optional[str] = None
    job_url: HttpUrl
    description: Optional[str] = None
    skills: List[str] = Field(default_factory=list)
    posted_date: Optional[datetime] = None
    scraped_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    job_hash: str = ""

    @field_validator("source", "title", "company")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("must not be blank")
        return value

    @model_validator(mode="after")
    def _ensure_hash(self) -> "JobPosting":
        # Auto-derive the dedup hash if the caller didn't supply one explicitly.
        if not self.job_hash:
            self.job_hash = generate_job_hash(self.title, self.company, str(self.job_url))
        return self

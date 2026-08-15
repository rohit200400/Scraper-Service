"""Company catalog loading for ATS and career-page collection.

The catalog is intentionally configuration-first: onboarding a company should
usually mean editing config/companies.yaml, not writing a custom scraper.
"""
from pathlib import Path
from typing import Any, Dict, Literal, Optional

import yaml
from pydantic import BaseModel, Field, model_validator

DEFAULT_COMPANIES_CONFIG_PATH = Path("config/companies.yaml")
SourceType = Literal["ats", "career_page"]


class CompanyConfig(BaseModel):
    enabled: bool = False
    source_type: SourceType
    display_name: Optional[str] = None
    ats: Optional[str] = None
    career_page: Optional[str] = None
    careers_url: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    ats_config: Dict[str, Any] = Field(default_factory=dict)
    career_page_config: Dict[str, Any] = Field(default_factory=dict)
    request_timeout: Optional[int] = Field(default=None, ge=1)
    max_retries: Optional[int] = Field(default=None, ge=0)
    max_response_bytes: Optional[int] = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _validate_strategy(self) -> "CompanyConfig":
        if self.source_type == "ats" and not self.ats:
            raise ValueError("ATS companies must define an ats provider")
        if self.source_type == "career_page" and not (self.career_page or self.careers_url):
            raise ValueError("career_page companies must define career_page or careers_url")
        return self


class CompaniesConfig(BaseModel):
    companies: Dict[str, CompanyConfig] = Field(default_factory=dict)


def load_companies_config(path: Optional[Path] = None) -> CompaniesConfig:
    """Load config/companies.yaml. Missing file means no company collectors."""
    path = path if path is not None else DEFAULT_COMPANIES_CONFIG_PATH
    if not path.exists():
        return CompaniesConfig()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return CompaniesConfig(**raw)


def get_enabled_companies(config: Optional[CompaniesConfig] = None) -> Dict[str, CompanyConfig]:
    """Return enabled company catalog entries keyed by company id."""
    config = config or load_companies_config()
    return {company_id: cfg for company_id, cfg in config.companies.items() if cfg.enabled}
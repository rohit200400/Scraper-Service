"""Loads and validates per-source configuration from YAML.

This lets you enable/disable sources and override per-source timeout,
retry, response-size, and scheduling behavior without touching code -
required once the number of sources grows past what's convenient to
hardcode.
"""
from pathlib import Path
from typing import Dict, List, Optional

import yaml
from pydantic import BaseModel, Field

DEFAULT_SOURCES_CONFIG_PATH = Path("config/sources.yaml")


class SourceOverride(BaseModel):
    enabled: bool = True
    request_timeout: Optional[int] = Field(default=None, ge=1)
    max_retries: Optional[int] = Field(default=None, ge=0)
    max_response_bytes: Optional[int] = Field(default=None, ge=1)
    concurrency_weight: Optional[int] = Field(default=None, ge=1)
    board_tokens: Optional[List[str]] = None
    company_slugs: Optional[List[str]] = None
    keyword: Optional[str] = None
    pages: Optional[int] = Field(default=None, ge=1)
    results_per_page: Optional[int] = Field(default=None, ge=1)
    headless: Optional[bool] = None


class SourcesConfig(BaseModel):
    sources: Dict[str, SourceOverride] = Field(default_factory=dict)


def load_source_config(path: Optional[Path] = None) -> SourcesConfig:
    """Load config/sources.yaml. Missing file means "no overrides, run everything"."""
    path = path if path is not None else DEFAULT_SOURCES_CONFIG_PATH
    if not path.exists():
        return SourcesConfig()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return SourcesConfig(**raw)


def get_enabled_source_names(config: Optional[SourcesConfig] = None) -> Optional[List[str]]:
    """Return enabled source names, or None if there's no config (meaning: run all)."""
    config = config or load_source_config()
    if not config.sources:
        return None
    return [name for name, override in config.sources.items() if override.enabled]

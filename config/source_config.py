"""Loads and validates per-source configuration from YAML.

This lets you enable/disable sources and override per-source timeout/retry
behavior without touching code - required once the number of sources grows
past what's convenient to hardcode.
"""
from pathlib import Path
from typing import List, Optional

import yaml
from pydantic import BaseModel, Field

DEFAULT_SOURCES_CONFIG_PATH = Path("config/sources.yaml")


class SourceConfig(BaseModel):
    name: str
    enabled: bool = True
    request_timeout: Optional[int] = Field(default=None, ge=1)
    max_retries: Optional[int] = Field(default=None, ge=0)


class SourcesConfig(BaseModel):
    sources: List[SourceConfig] = Field(default_factory=list)


def load_source_config(path: Path = DEFAULT_SOURCES_CONFIG_PATH) -> SourcesConfig:
    """Load config/sources.yaml. Missing file means "no overrides, run everything"."""
    if not path.exists():
        return SourcesConfig()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return SourcesConfig(**raw)


def get_enabled_source_names(config: Optional[SourcesConfig] = None) -> Optional[List[str]]:
    """Return enabled source names, or None if there's no config (meaning: run all)."""
    config = config or load_source_config()
    if not config.sources:
        return None
    return [source.name for source in config.sources if source.enabled]

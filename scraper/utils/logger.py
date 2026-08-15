"""Centralized loguru configuration, shared across the scraping service."""
import sys
from pathlib import Path

from loguru import logger

from config.settings import get_settings

_settings = get_settings()

logger.remove()

if _settings.log_json:
    logger.add(sys.stderr, level=_settings.log_level, serialize=True)
else:
    logger.add(
        sys.stderr,
        level=_settings.log_level,
        colorize=True,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | "
            "<cyan>{name}</cyan> - <level>{message}</level>"
        ),
    )

_log_dir = Path("storage/logs")
_log_dir.mkdir(parents=True, exist_ok=True)

logger.add(
    _log_dir / "scraper.log",
    level=_settings.log_level,
    rotation="10 MB",
    retention="14 days",
    encoding="utf-8",
    enqueue=True,
    serialize=_settings.log_json,
)

__all__ = ["logger"]

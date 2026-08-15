"""Entry point: discovers scrapers via the plugin registry, applies
config/sources.yaml overrides, and executes them concurrently. A failure
in one source is logged and skipped; it never aborts the others.
"""
from typing import List

from collector_manager import build_company_collectors
from config.settings import get_settings
from config.source_config import get_enabled_source_names, load_source_config
from scraper.base.base_scraper import BaseScraper
from scraper.base.registry import discover_scrapers
from scraper.runner import run_scrapers_concurrently
from scraper.utils.config_validator import validate_all_config
from scraper.utils.logger import logger


def build_scrapers() -> List[BaseScraper]:
    """Discover enabled job-board scrapers and configured company collectors."""
    registered = discover_scrapers()
    sources_config = load_source_config()
    enabled_names = get_enabled_source_names(sources_config)
    overrides = sources_config.sources

    scrapers: List[BaseScraper] = []
    weights: List[int] = []
    for name, scraper_cls in registered.items():
        if enabled_names is not None and name not in enabled_names:
            continue

        override = overrides.get(name)
        kwargs = {}
        if override is not None:
            if override.request_timeout is not None:
                kwargs["request_timeout"] = override.request_timeout
            if override.max_retries is not None:
                kwargs["max_retries"] = override.max_retries
            if override.max_response_bytes is not None:
                kwargs["max_response_bytes"] = override.max_response_bytes
            if name == "greenhouse" and override.board_tokens is not None:
                kwargs["board_tokens"] = override.board_tokens
            if name == "lever" and override.company_slugs is not None:
                kwargs["company_slugs"] = override.company_slugs
            if name == "naukri":
                if override.keyword is not None:
                    kwargs["keyword"] = override.keyword
                if override.pages is not None:
                    kwargs["pages"] = override.pages
                if override.results_per_page is not None:
                    kwargs["results_per_page"] = override.results_per_page
                if override.headless is not None:
                    kwargs["headless"] = override.headless

        scrapers.append(scraper_cls(**kwargs))
        weights.append(override.concurrency_weight if override and override.concurrency_weight else 1)

    # Best-effort scheduling priority: heavier sources are submitted to the pool first.
    ordered = [s for _, s in sorted(zip(weights, scrapers), key=lambda pair: pair[0], reverse=True)]
    return ordered + build_company_collectors()


def main() -> None:
    # Validate all configuration before running
    try:
        validate_all_config()
    except Exception as e:
        logger.bind(error=str(e)).error("config_validation_failed_startup")
        raise SystemExit(f"Configuration validation failed: {e}")
    
    settings = get_settings()
    scrapers = build_scrapers()

    results = run_scrapers_concurrently(scrapers, max_workers=settings.max_workers)
    summary = {name: len(jobs) for name, jobs in results.items()}

    logger.info(f"run_summary={summary}")


if __name__ == "__main__":
    main()


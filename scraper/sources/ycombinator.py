"""Y Combinator Jobs source - scaffold only.

YC's jobs board (workatastartup.com) is a JS-rendered SPA with no stable,
publicly documented JSON API, and scraping it reliably would require a
Playwright-based approach similar to Wellfound. This class is kept as an
extension point rather than guessing at an undocumented endpoint.
"""
from typing import List

from scraper.base.base_scraper import BaseScraper
from scraper.base.registry import register_scraper
from scraper.models.job_posting import JobPosting
from scraper.utils.logger import logger


@register_scraper
class YCombinatorScraper(BaseScraper):
    """Placeholder scraper for Y Combinator Jobs; not implemented yet."""

    name = "ycombinator"
    BASE_URL = "https://www.workatastartup.com"

    def fetch_jobs(self) -> List[JobPosting]:
        logger.bind(source=self.name).warning(
            "ycombinator_not_implemented: requires JS rendering (Playwright) and has no "
            "stable public API; returning no jobs"
        )
        return []

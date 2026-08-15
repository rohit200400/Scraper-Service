"""Wellfound (AngelList Talent) source - scaffold only.

Wellfound renders listings client-side and applies anti-bot protections,
so a plain requests/BeautifulSoup scraper is not feasible. This class is
kept as an extension point: a future implementation should use Playwright
(already a project dependency) to render the page before parsing, reusing
the retry/timeout/logging conventions from `BaseScraper`.
"""
from typing import List

from scraper.base.base_scraper import BaseScraper
from scraper.base.registry import register_scraper
from scraper.models.job_posting import JobPosting
from scraper.utils.logger import logger


@register_scraper
class WellfoundScraper(BaseScraper):
    """Placeholder scraper for Wellfound; not implemented yet."""

    name = "wellfound"
    BASE_URL = "https://wellfound.com"

    def fetch_jobs(self) -> List[JobPosting]:
        logger.bind(source=self.name).warning(
            "wellfound_not_implemented: requires JS rendering (Playwright) and is "
            "not yet implemented; returning no jobs"
        )
        return []

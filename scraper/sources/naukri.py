"""Naukri source: Selenium-backed browser scraper.

Naukri often blocks direct API requests. This scraper uses a real browser via
Selenium while still returning the existing JobPosting model and flowing
through BaseScraper.run() for validation, deduplication, health, stats, and
JSONL storage.
"""
from __future__ import annotations

import re
from typing import Any, List, Optional

from scraper.base.base_scraper import BaseScraper
from scraper.base.registry import register_scraper
from scraper.models.job_posting import JobPosting
from scraper.utils.logger import logger


@register_scraper
class NaukriScraper(BaseScraper):
    """Selenium scraper for Naukri search result pages."""

    name = "naukri"

    def __init__(
        self,
        keyword: str = "developer",
        pages: int = 1,
        results_per_page: Optional[int] = None,
        headless: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.keyword = keyword.strip() or "developer"
        self.pages = max(1, pages)
        self.results_per_page = results_per_page
        self.headless = headless

    def fetch_jobs(self) -> List[JobPosting]:
        driver = None
        try:
            driver = self._build_driver()
        except Exception as exc:  # noqa: BLE001 - browser availability is environmental
            logger.bind(source=self.name).warning(f"naukri_driver_unavailable error={exc!r}")
            return []

        jobs: List[JobPosting] = []
        try:
            for page in range(1, self.pages + 1):
                cards = self._load_search_results(driver, page)
                for card in cards:
                    job = self._parse_card(card)
                    if job is not None:
                        jobs.append(job)
        finally:
            try:
                driver.quit()
            except Exception:  # noqa: BLE001 - cleanup failure should not affect scraping
                logger.bind(source=self.name).warning("naukri_driver_quit_failed")
        return jobs

    def _build_driver(self):  # pragma: no cover - requires local Chrome/driver integration
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager

        options = Options()
        if self.headless:
            options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1440,1200")
        options.add_argument(f"--user-agent={self.settings.user_agent}")
        return webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

    def _load_search_results(self, driver: Any, page: int):  # pragma: no cover - requires Selenium runtime
        from selenium.common.exceptions import TimeoutException
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.support.ui import WebDriverWait

        url = self._search_url(page)
        driver.get(url)
        try:
            WebDriverWait(driver, self.request_timeout).until(
                EC.presence_of_all_elements_located((By.CLASS_NAME, "srp-jobtuple-wrapper"))
            )
        except TimeoutException:
            logger.bind(source=self.name, page=page, url=url).warning("naukri_results_timeout")
            return []
        return driver.find_elements(By.CLASS_NAME, "srp-jobtuple-wrapper")

    def _parse_card(self, card: Any) -> Optional[JobPosting]:
        title_element = self._find(card, "class name", "title")
        title = self._text(title_element)
        job_url = self._attribute(title_element, "href") or self._first_link(card)

        return self._build_job(
            source=self.name,
            title=title or "Unknown",
            company=self._text(self._find(card, "class name", "comp-name")) or "Unknown",
            location=self._text(self._find(card, "class name", "loc-wrap")) or "Not specified",
            salary=self._text(self._find(card, "class name", "sal-wrap")) or None,
            job_url=job_url,
            description=self._text(self._find(card, "class name", "job-desc")),
            skills=self._skills(card),
            posted_date=None,
        )

    def _skills(self, card: Any) -> List[str]:
        elements = self._find_many(card, "css selector", ".tags-gt li")
        if not elements:
            elements = self._find_many(card, "css selector", ".tag-li")
        return [text for element in elements if (text := self._text(element))]

    def _search_url(self, page: int) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", self.keyword.lower()).strip("-") or "developer"
        return f"https://www.naukri.com/{slug}-jobs-{page}"

    @staticmethod
    def _find(element: Any, by: str, value: str) -> Any:
        try:
            return element.find_element(by, value)
        except Exception:  # noqa: BLE001 - Selenium raises several not-found variants
            return None

    @staticmethod
    def _find_many(element: Any, by: str, value: str) -> List[Any]:
        try:
            return list(element.find_elements(by, value))
        except Exception:  # noqa: BLE001 - Selenium raises several not-found variants
            return []

    @staticmethod
    def _text(element: Any) -> Optional[str]:
        if element is None:
            return None
        text = getattr(element, "text", None)
        return text.strip() if isinstance(text, str) and text.strip() else None

    @staticmethod
    def _attribute(element: Any, name: str) -> Optional[str]:
        if element is None:
            return None
        try:
            value = element.get_attribute(name)
        except Exception:  # noqa: BLE001 - Selenium raises driver-specific exceptions
            return None
        return value.strip() if isinstance(value, str) and value.strip() else None

    def _first_link(self, card: Any) -> Optional[str]:
        link = self._find(card, "tag name", "a")
        return self._attribute(link, "href")

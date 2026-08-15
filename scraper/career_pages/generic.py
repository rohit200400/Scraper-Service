"""Generic direct career-page collector.

This collector supports configuration-driven JSON endpoints and a conservative
static-HTML fallback that extracts likely job-detail links from ordinary career
pages. JS-rendered pages still need a dedicated Playwright-based strategy.
"""
import re
from urllib.parse import urljoin, urlparse
from typing import Any, Dict, List, Optional

import requests
from bs4 import BeautifulSoup
from dateutil import parser as date_parser

from scraper.career_pages.base import BaseCareerPageCollector
from scraper.models.job_posting import JobPosting
from scraper.utils.logger import logger

_DEFAULT_JOB_LINK_KEYWORDS = ["job", "jobs", "opening", "openings", "position", "positions", "role", "roles"]
_DEFAULT_EXCLUDED_LINK_KEYWORDS = [
    "privacy",
    "terms",
    "cookie",
    "login",
    "signin",
    "sign-in",
    "logout",
    "benefits",
    "life-at",
    "culture",
    "blog",
    "events",
    "sitemap",
    "saved",
    "alerts",
    "recommendations",
    "application-status",
    "job-categories",
    "locations",
    "teams",
    "legal",
    "notice",
    "notices",
    "fraud",
    "talent-community",
    "access-application",
]
_GENERIC_TITLES = {
    "home",
    "careers",
    "career",
    "jobs",
    "job",
    "job search",
    "search jobs",
    "find jobs",
    "current openings",
    "view openings",
    "job offers",
    "join us",
    "join our talent network",
    "talent community",
    "saved jobs",
    "application status",
    "locations",
    "teams",
    "job categories",
    "career areas",
    "career paths",
    "early careers",
    "experienced professionals",
    "students and graduates",
    "students and new grads",
    "how we hire",
    "how to join us",
    "interview tips",
    "recruitment process",
    "why join",
    "why join us",
    "read more",
    "learn more",
    "click here",
    "faq",
    "site map",
    "sitemap",
}
_ROLE_WORDS = {
    "administrator",
    "agent",
    "analyst",
    "architect",
    "associate",
    "backend",
    "business",
    "consultant",
    "data",
    "designer",
    "developer",
    "director",
    "engineer",
    "frontend",
    "fullstack",
    "java",
    "lead",
    "manager",
    "ml",
    "processor",
    "product",
    "representative",
    "sap",
    "scientist",
    "software",
    "specialist",
    "support",
    "technical",
}
_STRONG_JOB_PATH = re.compile(r"/(?:job|jobs|opening|openings|position|positions|role|roles)/[^/?#]+", re.I)


class GenericCareerPageCollector(BaseCareerPageCollector):
    name = "career_page"

    def fetch_raw_jobs(self) -> List[Dict[str, Any]]:
        api_url = self.company_config.get("api_url") or self.careers_url
        if not api_url:
            logger.bind(source=self.name, company=self.company_id).warning("career_page_url_missing")
            return []
        try:
            response = self._request(api_url, params=self.company_config.get("params"))
        except requests.exceptions.RequestException as exc:
            status_code = exc.response.status_code if getattr(exc, "response", None) is not None else None
            logger.bind(source=self.name, company=self.company_id, status_code=status_code).warning(
                "career_page_fetch_skipped"
            )
            return []
        content_type = response.headers.get("Content-Type", "")
        if "json" not in content_type.lower() and not self.company_config.get("force_json", False):
            return self._extract_jobs_from_html(response.text, api_url)
        data = response.json()
        jobs_key = self.company_config.get("jobs_key", "jobs")
        entries = data.get(jobs_key, data if isinstance(data, list) else [])
        return entries if isinstance(entries, list) else []

    def _extract_jobs_from_html(self, html: str, page_url: str) -> List[Dict[str, Any]]:
        """Extract likely job links from a static HTML careers page."""
        soup = BeautifulSoup(html, "html.parser")
        has_custom_keywords = "job_link_keywords" in self.company_config
        keywords = self.company_config.get(
            "job_link_keywords",
            _DEFAULT_JOB_LINK_KEYWORDS,
        )
        excluded_keywords = self.company_config.get(
            "excluded_link_keywords",
            _DEFAULT_EXCLUDED_LINK_KEYWORDS,
        )
        max_links = int(self.company_config.get("max_html_links", 250))

        records: List[Dict[str, Any]] = []
        seen_urls = set()
        for anchor in soup.find_all("a", href=True):
            title = anchor.get_text(" ", strip=True)
            href = anchor["href"].strip()
            if not title or not href or href.startswith("#"):
                continue
            absolute_url = urljoin(page_url, href)
            if not self._is_likely_job_detail_link(
                title, absolute_url, keywords, excluded_keywords, has_custom_keywords
            ):
                continue
            if absolute_url in seen_urls:
                continue
            seen_urls.add(absolute_url)
            records.append(
                {
                    "title": title,
                    "location": self.company_config.get("default_location", "Not specified"),
                    "url": absolute_url,
                    "description": None,
                    "skills": [],
                }
            )
            if len(records) >= max_links:
                break

        if not records:
            logger.bind(source=self.name, company=self.company_id).warning("career_page_no_job_links_found")
        return records

    def _is_likely_job_detail_link(
        self,
        title: str,
        absolute_url: str,
        keywords: List[str],
        excluded_keywords: List[str],
        has_custom_keywords: bool,
    ) -> bool:
        title_normalized = " ".join(title.split())
        title_lower = title_normalized.lower()
        parsed = urlparse(absolute_url)
        path_lower = parsed.path.lower().rstrip("/")
        searchable = f"{title_lower} {absolute_url.lower()}"

        if not parsed.scheme.startswith("http"):
            return False
        if parsed.path.lower().endswith((".pdf", ".jpg", ".jpeg", ".png", ".webp", ".svg")):
            return False
        if title_lower.isdigit() or len(title_lower) < 4:
            return False
        if title_lower in _GENERIC_TITLES:
            return False
        if any(keyword in searchable for keyword in excluded_keywords):
            return False
        if has_custom_keywords and not any(keyword in searchable for keyword in keywords):
            return False

        path_segments = [segment for segment in path_lower.split("/") if segment]
        if path_segments and path_segments[-1] in {
            "jobs",
            "job",
            "careers",
            "career",
            "search",
            "jobsearch",
            "search-jobs",
            "saved-jobs",
            "job-search",
            "results",
        }:
            return False
        if any(segment in _DEFAULT_EXCLUDED_LINK_KEYWORDS for segment in path_segments):
            return False

        has_strong_job_path = bool(_STRONG_JOB_PATH.search(path_lower))
        title_words = set(re.findall(r"[a-zA-Z][a-zA-Z+.-]+", title_lower))
        has_role_title = bool(title_words & _ROLE_WORDS)

        return has_strong_job_path or has_role_title

    def normalize_job(self, raw_job: Dict[str, Any]) -> Optional[JobPosting]:
        return self._build_job(
            title=raw_job.get("title") or raw_job.get("name") or "Unknown",
            company=self.company_name,
            location=raw_job.get("location") or raw_job.get("office") or "Not specified",
            salary=raw_job.get("salary"),
            job_url=raw_job.get("url") or raw_job.get("job_url") or raw_job.get("absolute_url"),
            description=raw_job.get("description"),
            skills=raw_job.get("skills") or raw_job.get("tags") or [],
            posted_date=self._parse_date(raw_job.get("posted_date") or raw_job.get("created_at")),
        )

    @staticmethod
    def _parse_date(value: Optional[str]):
        if not value:
            return None
        try:
            return date_parser.parse(value)
        except (ValueError, OverflowError):
            return None
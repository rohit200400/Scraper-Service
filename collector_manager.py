"""Build company-level collectors from config/companies.yaml.

This module composes new ATS and career-page collectors with the existing
job-board registry without changing the registry itself.
"""
from typing import Dict, List, Type

from config.companies import CompanyConfig, get_enabled_companies, load_companies_config
from scraper.ats.ashby import AshbyATSCollector
from scraper.ats.base import BaseATSCollector
from scraper.ats.greenhouse import GreenhouseATSCollector
from scraper.ats.lever import LeverATSCollector
from scraper.ats.smartrecruiters import SmartRecruitersATSCollector
from scraper.ats.workday import WorkdayATSCollector
from scraper.base.base_scraper import BaseScraper
from scraper.career_pages.base import BaseCareerPageCollector
from scraper.career_pages.generic import GenericCareerPageCollector
from scraper.career_pages.greenhouse_careers import GreenhouseCareerPageCollector
from scraper.career_pages.lever_careers import LeverCareerPageCollector
from scraper.career_pages.workday_careers import WorkdayCareerPageCollector
from scraper.utils.logger import logger

ATS_COLLECTORS: Dict[str, Type[BaseATSCollector]] = {
    "greenhouse": GreenhouseATSCollector,
    "lever": LeverATSCollector,
    "workday": WorkdayATSCollector,
    "ashby": AshbyATSCollector,
    "smartrecruiters": SmartRecruitersATSCollector,
}

CAREER_PAGE_COLLECTORS: Dict[str, Type[BaseCareerPageCollector]] = {
    "generic": GenericCareerPageCollector,
    "workday": WorkdayCareerPageCollector,
    "greenhouse": GreenhouseCareerPageCollector,
    "lever": LeverCareerPageCollector,
}


def build_company_collectors() -> List[BaseScraper]:
    """Load enabled companies and instantiate the appropriate collector for each."""
    config = load_companies_config()
    collectors: List[BaseScraper] = []
    for company_id, company in get_enabled_companies(config).items():
        collector = _build_company_collector(company_id, company)
        if collector is not None:
            collectors.append(collector)
    return collectors


def _build_company_collector(company_id: str, company: CompanyConfig) -> BaseScraper | None:
    kwargs = _common_kwargs(company_id, company)
    if company.source_type == "ats":
        collector_cls = ATS_COLLECTORS.get(company.ats or "")
        if collector_cls is None:
            logger.bind(company=company_id, ats=company.ats).warning("unsupported_ats_provider")
            return None
        return collector_cls(company_config=company.ats_config, **_provider_kwargs(company), **kwargs)

    strategy = company.career_page or "generic"
    collector_cls = CAREER_PAGE_COLLECTORS.get(strategy)
    if collector_cls is None:
        logger.bind(company=company_id, career_page=strategy).warning("unsupported_career_page_strategy")
        return None
    return collector_cls(careers_url=company.careers_url, company_config=company.career_page_config, **kwargs)


def _common_kwargs(company_id: str, company: CompanyConfig) -> dict:
    kwargs = {
        "company_id": company_id,
        "company_name": company.display_name or company_id.replace("-", " ").replace("_", " ").title(),
    }
    if company.request_timeout is not None:
        kwargs["request_timeout"] = company.request_timeout
    if company.max_retries is not None:
        kwargs["max_retries"] = company.max_retries
    if company.max_response_bytes is not None:
        kwargs["max_response_bytes"] = company.max_response_bytes
    return kwargs


def _provider_kwargs(company: CompanyConfig) -> dict:
    if company.ats == "greenhouse" and company.ats_config.get("board_token"):
        return {"board_token": company.ats_config["board_token"]}
    if company.ats == "lever" and company.ats_config.get("company_slug"):
        return {"company_slug": company.ats_config["company_slug"]}
    if company.ats == "ashby" and company.ats_config.get("organization"):
        return {"organization": company.ats_config["organization"]}
    if company.ats == "smartrecruiters" and company.ats_config.get("company_identifier"):
        return {"company_identifier": company.ats_config["company_identifier"]}
    return {}
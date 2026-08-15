from config.companies import CompaniesConfig, CompanyConfig
from collector_manager import build_company_collectors
from scraper.ats.greenhouse import GreenhouseATSCollector
from scraper.career_pages.generic import GenericCareerPageCollector


def test_build_company_collectors_routes_enabled_companies(monkeypatch):
    config = CompaniesConfig(
        companies={
            "databricks": CompanyConfig(
                enabled=True,
                source_type="ats",
                ats="greenhouse",
                display_name="Databricks",
                ats_config={"board_token": "databricks"},
            ),
            "phonepe": CompanyConfig(
                enabled=True,
                source_type="career_page",
                career_page="generic",
                display_name="PhonePe",
                careers_url="https://example.com/jobs",
            ),
            "disabled": CompanyConfig(enabled=False, source_type="ats", ats="lever"),
        }
    )
    monkeypatch.setattr("collector_manager.load_companies_config", lambda: config)

    collectors = build_company_collectors()

    assert len(collectors) == 2
    assert any(isinstance(collector, GreenhouseATSCollector) for collector in collectors)
    assert any(isinstance(collector, GenericCareerPageCollector) for collector in collectors)
    assert {collector.company_id for collector in collectors} == {"databricks", "phonepe"}


def test_build_company_collectors_skips_unsupported_provider(monkeypatch):
    config = CompaniesConfig(
        companies={
            "badco": CompanyConfig(enabled=True, source_type="ats", ats="unknownats"),
        }
    )
    monkeypatch.setattr("collector_manager.load_companies_config", lambda: config)

    assert build_company_collectors() == []
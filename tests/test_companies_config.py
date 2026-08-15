import pytest

from config.companies import CompaniesConfig, CompanyConfig, get_enabled_companies, load_companies_config


def test_load_companies_config_missing_file_returns_empty(tmp_path):
    config = load_companies_config(tmp_path / "missing.yaml")
    assert config.companies == {}


def test_load_companies_config_parses_catalog(tmp_path):
    path = tmp_path / "companies.yaml"
    path.write_text(
        """
companies:
  databricks:
    enabled: true
    source_type: ats
    ats: greenhouse
    display_name: Databricks
    ats_config:
      board_token: databricks
  phonepe:
    enabled: false
    source_type: career_page
    career_page: generic
    careers_url: https://www.phonepe.com/careers/jobs/
""",
        encoding="utf-8",
    )

    config = load_companies_config(path)

    assert config.companies["databricks"].source_type == "ats"
    assert config.companies["databricks"].ats_config["board_token"] == "databricks"
    assert config.companies["phonepe"].source_type == "career_page"


def test_get_enabled_companies_filters_disabled():
    config = CompaniesConfig(
        companies={
            "databricks": CompanyConfig(enabled=True, source_type="ats", ats="greenhouse"),
            "phonepe": CompanyConfig(
                enabled=False,
                source_type="career_page",
                career_page="generic",
                careers_url="https://example.com/jobs",
            ),
        }
    )

    assert list(get_enabled_companies(config).keys()) == ["databricks"]


def test_company_config_requires_strategy_details():
    with pytest.raises(ValueError):
        CompanyConfig(source_type="ats")
    with pytest.raises(ValueError):
        CompanyConfig(source_type="career_page")
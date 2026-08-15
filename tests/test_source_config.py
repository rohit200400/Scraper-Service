import pytest

from config.source_config import (
    SourceOverride,
    SourcesConfig,
    get_enabled_source_names,
    load_source_config,
)


def _write_yaml(tmp_path, content):
    path = tmp_path / "sources.yaml"
    path.write_text(content, encoding="utf-8")
    return path


def test_load_source_config_missing_file_returns_empty(tmp_path):
    config = load_source_config(tmp_path / "does_not_exist.yaml")
    assert config.sources == {}


def test_load_source_config_parses_dict_schema(tmp_path):
    path = _write_yaml(
        tmp_path,
                """
sources:
    remoteok:
        enabled: true
        request_timeout: 15
        max_retries: 2
        max_response_bytes: 1000
        concurrency_weight: 3
    naukri:
        enabled: true
        keyword: data scientist
        pages: 2
        results_per_page: 20
        headless: false
    wellfound:
        enabled: false
""",
    )
    config = load_source_config(path)

    assert set(config.sources.keys()) == {"remoteok", "naukri", "wellfound"}
    assert config.sources["remoteok"].enabled is True
    assert config.sources["remoteok"].request_timeout == 15
    assert config.sources["remoteok"].concurrency_weight == 3
    assert config.sources["naukri"].keyword == "data scientist"
    assert config.sources["naukri"].pages == 2
    assert config.sources["naukri"].results_per_page == 20
    assert config.sources["naukri"].headless is False
    assert config.sources["wellfound"].enabled is False


def test_get_enabled_source_names_filters_disabled():
    config = SourcesConfig(
        sources={
            "remoteok": SourceOverride(enabled=True),
            "wellfound": SourceOverride(enabled=False),
        }
    )
    assert get_enabled_source_names(config) == ["remoteok"]


def test_get_enabled_source_names_returns_none_when_no_sources():
    config = SourcesConfig()
    assert get_enabled_source_names(config) is None


def test_source_override_rejects_invalid_values():
    with pytest.raises(ValueError):
        SourceOverride(request_timeout=0)
    with pytest.raises(ValueError):
        SourceOverride(max_retries=-1)
    with pytest.raises(ValueError):
        SourceOverride(pages=0)

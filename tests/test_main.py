from main import build_scrapers
from scraper.base.registry import _REGISTRY


def test_build_scrapers_returns_instances_for_enabled_sources(monkeypatch, tmp_path):
    yaml_content = """
sources:
  remoteok:
    enabled: true
    concurrency_weight: 5
  remotive:
    enabled: true
    concurrency_weight: 1
  wellfound:
    enabled: false
  ycombinator:
    enabled: false
"""
    config_path = tmp_path / "sources.yaml"
    config_path.write_text(yaml_content, encoding="utf-8")

    import config.source_config as source_config_module

    monkeypatch.setattr(source_config_module, "DEFAULT_SOURCES_CONFIG_PATH", config_path)

    scrapers = build_scrapers()
    names = [s.name for s in scrapers]

    assert "remoteok" in names
    assert "remotive" in names
    assert "wellfound" not in names
    assert "ycombinator" not in names
    # Heavier (concurrency_weight) sources come first.
    assert names.index("remoteok") < names.index("remotive")

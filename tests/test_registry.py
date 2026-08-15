import pytest

from scraper.base.base_scraper import BaseScraper
from scraper.base.registry import (
    _REGISTRY,
    discover_scrapers,
    get_registered_scrapers,
    register_scraper,
)


@pytest.fixture
def unregister_after():
    """Remove any test-registered names from the shared registry afterward."""
    registered_names = []
    yield registered_names
    for name in registered_names:
        _REGISTRY.pop(name, None)


def test_register_scraper_adds_to_registry(unregister_after):
    @register_scraper
    class DummyScraper(BaseScraper):
        name = "dummy_test_source"

        def fetch_jobs(self):
            return []

    unregister_after.append(DummyScraper.name)

    assert get_registered_scrapers()["dummy_test_source"] is DummyScraper


def test_register_scraper_rejects_missing_name():
    with pytest.raises(ValueError):

        @register_scraper
        class BadScraper(BaseScraper):
            def fetch_jobs(self):
                return []


def test_register_scraper_rejects_duplicate_name(unregister_after):
    @register_scraper
    class FirstScraper(BaseScraper):
        name = "dummy_dup_source"

        def fetch_jobs(self):
            return []

    unregister_after.append(FirstScraper.name)

    with pytest.raises(ValueError):

        @register_scraper
        class SecondScraper(BaseScraper):
            name = "dummy_dup_source"

            def fetch_jobs(self):
                return []


def test_register_scraper_is_idempotent_for_same_class(unregister_after):
    @register_scraper
    class IdempotentScraper(BaseScraper):
        name = "dummy_idempotent_source"

        def fetch_jobs(self):
            return []

    unregister_after.append(IdempotentScraper.name)

    # Re-registering the exact same class must not raise.
    register_scraper(IdempotentScraper)
    assert get_registered_scrapers()["dummy_idempotent_source"] is IdempotentScraper


def test_discover_scrapers_finds_real_sources():
    discovered = discover_scrapers()
    assert {"remoteok", "remotive", "wellfound"}.issubset(discovered.keys())

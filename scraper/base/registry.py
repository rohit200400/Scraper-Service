"""Plugin registry for scraper sources.

Sources register themselves via the `@register_scraper` decorator instead of
being hardcoded into main.py. `discover_scrapers()` imports every module
under `scraper/sources/` so their decorators run, then returns whatever is
registered - adding a new source only requires dropping in a new file.
"""
import importlib
import pkgutil
from typing import Dict, Type

from scraper.base.base_scraper import BaseScraper

_REGISTRY: Dict[str, Type[BaseScraper]] = {}


def register_scraper(cls: Type[BaseScraper]) -> Type[BaseScraper]:
    """Class decorator that registers a BaseScraper subclass under its `name`."""
    name = getattr(cls, "name", None)
    if not name or name == BaseScraper.name:
        raise ValueError(f"{cls.__name__} must define a unique 'name' before registering")
    existing = _REGISTRY.get(name)
    if existing is not None and existing is not cls:
        raise ValueError(
            f"duplicate scraper name '{name}': already registered to {existing.__name__}"
        )
    _REGISTRY[name] = cls
    return cls


def get_registered_scrapers() -> Dict[str, Type[BaseScraper]]:
    """Return a copy of the current registry (name -> scraper class)."""
    return dict(_REGISTRY)


def discover_scrapers(package: str = "scraper.sources") -> Dict[str, Type[BaseScraper]]:
    """Import every module in `package` so their @register_scraper calls run."""
    pkg = importlib.import_module(package)
    for _, module_name, _ in pkgutil.iter_modules(pkg.__path__, prefix=f"{package}."):
        importlib.import_module(module_name)
    return get_registered_scrapers()

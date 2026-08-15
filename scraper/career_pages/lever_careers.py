"""Career-page adapter for Lever-hosted company career pages."""
from scraper.career_pages.generic import GenericCareerPageCollector


class LeverCareerPageCollector(GenericCareerPageCollector):
    name = "lever_careers"
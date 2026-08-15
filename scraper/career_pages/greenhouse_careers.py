"""Career-page adapter for Greenhouse-hosted company career pages."""
from scraper.career_pages.generic import GenericCareerPageCollector


class GreenhouseCareerPageCollector(GenericCareerPageCollector):
    name = "greenhouse_careers"
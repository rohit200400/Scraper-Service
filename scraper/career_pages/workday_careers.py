"""Career-page adapter for Workday-hosted company career pages."""
from scraper.career_pages.generic import GenericCareerPageCollector


class WorkdayCareerPageCollector(GenericCareerPageCollector):
    name = "workday_careers"
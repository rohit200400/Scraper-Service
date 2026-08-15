from scraper.sources.naukri import NaukriScraper


class FakeElement:
    def __init__(self, text="", attrs=None):
        self.text = text
        self._attrs = attrs or {}

    def get_attribute(self, name):
        return self._attrs.get(name)


class FakeCard:
    def __init__(self, fields=None, skills=None, fallback_link=None):
        self.fields = fields or {}
        self.skills = [FakeElement(skill) for skill in (skills or [])]
        self.fallback_link = fallback_link

    def find_element(self, by, value):
        if by == "class name" and value in self.fields:
            return self.fields[value]
        if by == "tag name" and value == "a" and self.fallback_link:
            return FakeElement(attrs={"href": self.fallback_link})
        raise LookupError(value)

    def find_elements(self, by, value):
        if by == "css selector" and value == ".tags-gt li":
            return self.skills
        return []


class FakeDriver:
    def __init__(self, cards):
        self.cards = cards
        self.quit_called = False

    def quit(self):
        self.quit_called = True


class QuitFailingDriver(FakeDriver):
    def quit(self):
        self.quit_called = True
        raise RuntimeError("quit failed")


def _valid_card():
    return FakeCard(
        fields={
            "title": FakeElement("Python Developer", {"href": "https://www.naukri.com/python-developer-job-123"}),
            "comp-name": FakeElement("Acme Corp"),
            "loc-wrap": FakeElement("Bengaluru"),
            "sal-wrap": FakeElement("10-20 LPA"),
            "job-desc": FakeElement("Build APIs."),
        },
        skills=["python", "django", "aws"],
    )


def test_fetch_jobs_parses_selenium_cards(monkeypatch):
    scraper = NaukriScraper(keyword="developer", pages=1, headless=True)
    driver = FakeDriver([_valid_card()])
    monkeypatch.setattr(scraper, "_build_driver", lambda: driver)
    monkeypatch.setattr(scraper, "_load_search_results", lambda driver, page: driver.cards)

    jobs = scraper.fetch_jobs()

    assert len(jobs) == 1
    assert jobs[0].source == "naukri"
    assert jobs[0].title == "Python Developer"
    assert jobs[0].company == "Acme Corp"
    assert jobs[0].location == "Bengaluru"
    assert jobs[0].salary == "10-20 LPA"
    assert jobs[0].skills == ["python", "django", "aws"]
    assert str(jobs[0].job_url) == "https://www.naukri.com/python-developer-job-123"
    assert driver.quit_called is True


def test_fetch_jobs_skips_invalid_cards(monkeypatch):
    scraper = NaukriScraper(keyword="developer", pages=1)
    invalid = FakeCard(
        fields={
            "title": FakeElement("Invalid Role", {"href": "https://www.naukri.com/invalid-role"}),
            "comp-name": FakeElement("Unknown"),
            "loc-wrap": FakeElement("Remote"),
        }
    )
    driver = FakeDriver([invalid])
    monkeypatch.setattr(scraper, "_build_driver", lambda: driver)
    monkeypatch.setattr(scraper, "_load_search_results", lambda driver, page: driver.cards)

    jobs = scraper.fetch_jobs()

    assert jobs == []
    assert scraper._rejected_records[0]["reason"] == "invalid_company"
    assert driver.quit_called is True


def test_fetch_jobs_returns_empty_when_driver_unavailable(monkeypatch):
    scraper = NaukriScraper(keyword="developer")
    monkeypatch.setattr(scraper, "_build_driver", lambda: (_ for _ in ()).throw(RuntimeError("no chrome")))

    assert scraper.fetch_jobs() == []


def test_fetch_jobs_ignores_driver_quit_failure(monkeypatch):
    scraper = NaukriScraper(keyword="developer", pages=1)
    driver = QuitFailingDriver([_valid_card()])
    monkeypatch.setattr(scraper, "_build_driver", lambda: driver)
    monkeypatch.setattr(scraper, "_load_search_results", lambda driver, page: driver.cards)

    jobs = scraper.fetch_jobs()

    assert len(jobs) == 1
    assert driver.quit_called is True


def test_parse_card_uses_fallback_link_when_title_has_no_href():
    scraper = NaukriScraper(keyword="developer")
    card = FakeCard(
        fields={
            "title": FakeElement("Data Scientist"),
            "comp-name": FakeElement("Acme Corp"),
            "loc-wrap": FakeElement("Pune"),
        },
        fallback_link="https://www.naukri.com/data-scientist-job-456",
    )

    job = scraper._parse_card(card)

    assert job is not None
    assert job.title == "Data Scientist"
    assert str(job.job_url) == "https://www.naukri.com/data-scientist-job-456"


def test_search_url_slugifies_keyword():
    scraper = NaukriScraper(keyword="Data Scientist / ML", pages=1)
    assert scraper._search_url(2) == "https://www.naukri.com/data-scientist-ml-jobs-2"


def test_find_helpers_handle_missing_elements():
    scraper = NaukriScraper(keyword="developer")
    card = FakeCard()

    assert scraper._find(card, "class name", "missing") is None
    assert scraper._find_many(card, "css selector", ".missing") == []
    assert scraper._text(None) is None
    assert scraper._attribute(None, "href") is None


def test_attribute_and_first_link_handle_driver_exceptions():
    class BrokenAttributeElement:
        text = "Broken"

        def get_attribute(self, name):
            raise RuntimeError("broken")

    scraper = NaukriScraper(keyword="developer")
    card = FakeCard(fields={"title": BrokenAttributeElement()})

    assert scraper._attribute(BrokenAttributeElement(), "href") is None
    assert scraper._first_link(card) is None

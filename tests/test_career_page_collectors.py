from unittest.mock import MagicMock

from scraper.career_pages.generic import GenericCareerPageCollector


def _mock_response(json_data, content_type="application/json"):
    response = MagicMock()
    response.json.return_value = json_data
    response.text = json_data if isinstance(json_data, str) else ""
    response.raise_for_status.return_value = None
    response.headers = {"Content-Type": content_type}
    return response


def test_generic_career_page_collector_normalizes_json_jobs(monkeypatch):
    collector = GenericCareerPageCollector(
        company_id="phonepe",
        company_name="PhonePe",
        careers_url="https://example.com/jobs",
        company_config={"jobs_key": "jobs"},
    )
    monkeypatch.setattr(
        collector,
        "_request",
        lambda *a, **k: _mock_response(
            {
                "jobs": [
                    {
                        "title": "Backend Engineer",
                        "location": "Bengaluru",
                        "url": "https://example.com/jobs/backend-engineer",
                        "description": "Build payments.",
                        "skills": ["python"],
                        "posted_date": "2026-08-01T00:00:00Z",
                    }
                ]
            }
        ),
    )

    jobs = collector.fetch_jobs()

    assert len(jobs) == 1
    assert jobs[0].source == "career_page"
    assert jobs[0].source_type == "career_page"
    assert jobs[0].company_id == "phonepe"


def test_generic_career_page_collector_extracts_jobs_from_static_html(monkeypatch):
    collector = GenericCareerPageCollector(
        company_id="phonepe", company_name="PhonePe", careers_url="https://example.com/jobs"
    )
    html = """
    <html><body>
      <a href="/jobs/backend-engineer">Backend Engineer</a>
      <a href="https://example.com/careers/data-scientist">Data Scientist</a>
      <a href="/privacy">Privacy Policy</a>
            <a href="/careers/job-search/">Job search</a>
            <a href="/careers/career-paths/">Career paths</a>
    </body></html>
    """
    monkeypatch.setattr(collector, "_request", lambda *a, **k: _mock_response(html, "text/html"))

    jobs = collector.fetch_jobs()

    assert len(jobs) == 2
    assert jobs[0].title == "Backend Engineer"
    assert str(jobs[0].job_url) == "https://example.com/jobs/backend-engineer"
    assert jobs[0].company == "PhonePe"


def test_generic_career_page_collector_returns_empty_when_no_job_links(monkeypatch):
    collector = GenericCareerPageCollector(
        company_id="phonepe", company_name="PhonePe", careers_url="https://example.com/jobs"
    )
    monkeypatch.setattr(collector, "_request", lambda *a, **k: _mock_response("<html></html>", "text/html"))

    assert collector.fetch_jobs() == []


def test_generic_career_page_collector_honors_html_link_config(monkeypatch):
    collector = GenericCareerPageCollector(
        company_id="phonepe",
        company_name="PhonePe",
        careers_url="https://example.com/careers",
        company_config={
            "job_link_keywords": ["opening"],
            "excluded_link_keywords": ["intern"],
            "default_location": "India",
            "max_html_links": 1,
        },
    )
    html = """
    <html><body>
      <a href="/opening/backend-engineer">Backend Engineer Opening</a>
      <a href="/opening/intern">Engineering Intern Opening</a>
      <a href="/jobs/data-engineer">Data Engineer Job</a>
    </body></html>
    """
    monkeypatch.setattr(collector, "_request", lambda *a, **k: _mock_response(html, "text/html"))

    jobs = collector.fetch_jobs()

    assert len(jobs) == 1
    assert jobs[0].title == "Backend Engineer Opening"
    assert jobs[0].location == "India"


def test_generic_career_page_collector_rejects_navigation_links_from_real_pages(monkeypatch):
        collector = GenericCareerPageCollector(
                company_id="capgemini", company_name="Capgemini", careers_url="https://www.capgemini.com/careers/"
        )
        html = """
        <html><body>
            <a href="/careers/">Careers</a>
            <a href="/careers/why-join-capgemini/">Why join Capgemini</a>
            <a href="/careers/career-paths/">Career paths</a>
            <a href="/careers/join-capgemini/job-search/">Job search</a>
            <a href="/global-en/jobs/00069922902/fullstack-developer/">Fullstack Developer</a>
            <a href="/global-en/jobs/?page=2#results">2</a>
        </body></html>
        """
        monkeypatch.setattr(collector, "_request", lambda *a, **k: _mock_response(html, "text/html"))

        jobs = collector.fetch_jobs()

        assert len(jobs) == 1
        assert jobs[0].title == "Fullstack Developer"
        assert str(jobs[0].job_url) == "https://www.capgemini.com/global-en/jobs/00069922902/fullstack-developer/"


def test_generic_career_page_collector_rejects_country_and_account_links(monkeypatch):
        collector = GenericCareerPageCollector(
                company_id="accenture", company_name="Accenture", careers_url="https://www.accenture.com/us-en/careers"
        )
        html = """
        <html><body>
            <a href="/ar-es/careers">Argentina (Spanish)</a>
            <a href="/in-en/careers">India (English)</a>
            <a href="/us-en/careers/saved-jobs">Saved Jobs</a>
            <a href="/us-en/careers/support/labor-condition-applications">Labor Condition Applications</a>
            <a href="/jobs/software-engineer-123">Software Engineer</a>
        </body></html>
        """
        monkeypatch.setattr(collector, "_request", lambda *a, **k: _mock_response(html, "text/html"))

        jobs = collector.fetch_jobs()

        assert len(jobs) == 1
        assert jobs[0].title == "Software Engineer"
from unittest.mock import MagicMock

import requests

from scraper.ats.ashby import AshbyATSCollector
from scraper.ats.greenhouse import GreenhouseATSCollector
from scraper.ats.lever import LeverATSCollector
from scraper.ats.smartrecruiters import SmartRecruitersATSCollector
from scraper.ats.workday import WorkdayATSCollector


def _mock_response(json_data):
    response = MagicMock()
    response.json.return_value = json_data
    response.raise_for_status.return_value = None
    response.headers = {"Content-Type": "application/json"}
    return response


def test_greenhouse_ats_collector_paginates_and_normalizes(monkeypatch):
    collector = GreenhouseATSCollector(
        company_id="databricks",
        company_name="Databricks",
        company_config={"board_token": "databricks", "max_pages": 3},
    )
    responses = [
        _mock_response(
            {
                "jobs": [
                    {
                        "title": "Data Engineer",
                        "location": {"name": "Remote"},
                        "absolute_url": "https://boards.greenhouse.io/databricks/jobs/1",
                        "content": "Build data products.",
                        "updated_at": "2026-08-01T00:00:00Z",
                    }
                ]
            }
        ),
        _mock_response({"jobs": []}),
    ]
    monkeypatch.setattr(collector, "_request", lambda *a, **k: responses.pop(0))

    jobs = collector.fetch_jobs()

    assert len(jobs) == 1
    assert jobs[0].source == "greenhouse"
    assert jobs[0].source_type == "ats"
    assert jobs[0].company_id == "databricks"
    assert jobs[0].company == "Databricks"


def test_lever_ats_collector_normalizes(monkeypatch):
    collector = LeverATSCollector(
        company_id="atlassian",
        company_name="Atlassian",
        company_config={"company_slug": "atlassian"},
    )
    monkeypatch.setattr(
        collector,
        "_request",
        lambda *a, **k: _mock_response(
            [
                {
                    "text": "Platform Engineer",
                    "categories": {"location": "Sydney"},
                    "hostedUrl": "https://jobs.lever.co/atlassian/1",
                    "descriptionPlain": "Build platforms.",
                    "createdAt": 1700000000000,
                    "tags": ["python"],
                }
            ]
        ),
    )

    jobs = collector.fetch_jobs()

    assert len(jobs) == 1
    assert jobs[0].source_type == "ats"
    assert jobs[0].source == "lever"


def test_workday_collector_returns_empty_without_api_url():
    collector = WorkdayATSCollector(company_id="microsoft", company_name="Microsoft")
    assert collector.fetch_jobs() == []


def test_ats_collector_skips_request_exceptions(monkeypatch):
    collector = GreenhouseATSCollector(
        company_id="badco", company_name="BadCo", company_config={"board_token": "badco"}
    )
    monkeypatch.setattr(collector, "fetch_raw_jobs", lambda: (_ for _ in ()).throw(requests.Timeout("boom")))

    assert collector.fetch_jobs() == []


def test_ashby_collector_normalizes(monkeypatch):
    collector = AshbyATSCollector(
        company_id="exampleco", company_name="ExampleCo", company_config={"organization": "exampleco"}
    )
    monkeypatch.setattr(
        collector,
        "_request",
        lambda *a, **k: _mock_response(
            {
                "jobs": [
                    {
                        "title": "ML Engineer",
                        "location": {"name": "Remote"},
                        "jobUrl": "https://jobs.ashbyhq.com/exampleco/1",
                        "descriptionPlain": "Train models.",
                        "publishedDate": "2026-08-01T00:00:00Z",
                    }
                ]
            }
        ),
    )

    assert collector.fetch_jobs()[0].source == "ashby"


def test_smartrecruiters_collector_paginates(monkeypatch):
    collector = SmartRecruitersATSCollector(
        company_id="servicenow",
        company_name="ServiceNow",
        company_config={"company_identifier": "servicenow", "limit": 1},
    )
    responses = [
        _mock_response(
            {
                "totalFound": 2,
                "content": [
                    {
                        "name": "Engineer I",
                        "location": {"fullLocation": "Remote"},
                        "ref": "https://jobs.smartrecruiters.com/servicenow/1",
                        "releasedDate": "2026-08-01T00:00:00Z",
                    }
                ],
            }
        ),
        _mock_response(
            {
                "totalFound": 2,
                "content": [
                    {
                        "name": "Engineer II",
                        "location": {"fullLocation": "Remote"},
                        "ref": "https://jobs.smartrecruiters.com/servicenow/2",
                        "releasedDate": "2026-08-01T00:00:00Z",
                    }
                ],
            }
        ),
    ]
    monkeypatch.setattr(collector, "_request", lambda *a, **k: responses.pop(0))

    jobs = collector.fetch_jobs()

    assert len(jobs) == 2
    assert {job.title for job in jobs} == {"Engineer I", "Engineer II"}
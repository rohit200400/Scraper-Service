import pytest


@pytest.fixture
def valid_job_kwargs():
    """Minimal valid keyword args for constructing a JobPosting."""
    return {
        "source": "remoteok",
        "title": "Senior Python Engineer",
        "company": "Acme Corp",
        "location": "Remote",
        "salary": "$120,000 - $150,000",
        "job_url": "https://remoteok.com/remote-jobs/123-senior-python-engineer",
        "description": "Build and maintain our data platform.",
        "skills": ["python", "aws", "postgres"],
        "posted_date": "2026-08-01T00:00:00",
    }


@pytest.fixture
def remoteok_raw_entry():
    return {
        "id": "123",
        "position": "Backend Engineer",
        "company": "Acme Corp",
        "location": "Remote",
        "url": "https://remoteok.com/remote-jobs/123-backend-engineer",
        "tags": ["python", "django"],
        "date": "2026-08-01T00:00:00",
        "description": "Work on our backend services.",
        "salary_min": 100000,
        "salary_max": 140000,
    }


@pytest.fixture
def remoteok_raw_feed(remoteok_raw_entry):
    return [
        {"legal": "https://remoteok.com/legal", "id": 0},  # legal notice, not a job
        remoteok_raw_entry,
        {"position": "", "company": "Acme Corp", "url": "https://remoteok.com/x"},  # invalid: blank title
    ]

import pytest
from pydantic import ValidationError

from scraper.models.job_posting import JobPosting
from scraper.utils.hashing import generate_job_hash


def test_valid_job_posting_creates_hash(valid_job_kwargs):
    job = JobPosting(**valid_job_kwargs)

    assert job.title == valid_job_kwargs["title"]
    assert len(job.job_hash) == 64
    assert job.job_hash == generate_job_hash(
        job.title, job.company, str(job.job_url)
    )


def test_scraped_at_defaults_to_now(valid_job_kwargs):
    job = JobPosting(**valid_job_kwargs)
    assert job.scraped_at is not None


def test_skills_defaults_to_empty_list(valid_job_kwargs):
    kwargs = dict(valid_job_kwargs)
    kwargs.pop("skills")
    job = JobPosting(**kwargs)
    assert job.skills == []


@pytest.mark.parametrize("field", ["title", "company", "source"])
def test_blank_required_fields_raise(valid_job_kwargs, field):
    kwargs = dict(valid_job_kwargs)
    kwargs[field] = "   "
    with pytest.raises(ValidationError):
        JobPosting(**kwargs)


def test_invalid_job_url_raises(valid_job_kwargs):
    kwargs = dict(valid_job_kwargs)
    kwargs["job_url"] = "not-a-valid-url"
    with pytest.raises(ValidationError):
        JobPosting(**kwargs)


def test_explicit_job_hash_is_preserved(valid_job_kwargs):
    kwargs = dict(valid_job_kwargs)
    kwargs["job_hash"] = "a" * 64
    job = JobPosting(**kwargs)
    assert job.job_hash == "a" * 64

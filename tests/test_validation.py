from scraper.utils.validation import build_job_posting


def test_build_job_posting_success(valid_job_kwargs):
    job, reason = build_job_posting(valid_job_kwargs)
    assert reason is None
    assert job is not None
    assert job.title == valid_job_kwargs["title"]


def test_build_job_posting_missing_title(valid_job_kwargs):
    kwargs = dict(valid_job_kwargs)
    kwargs["title"] = ""
    job, reason = build_job_posting(kwargs)
    assert job is None
    assert reason == "invalid_title"


def test_build_job_posting_missing_company(valid_job_kwargs):
    kwargs = dict(valid_job_kwargs)
    kwargs["company"] = "Unknown"
    job, reason = build_job_posting(kwargs)
    assert job is None
    assert reason == "invalid_company"


def test_build_job_posting_invalid_url(valid_job_kwargs):
    kwargs = dict(valid_job_kwargs)
    kwargs["job_url"] = "javascript:alert(1)"
    job, reason = build_job_posting(kwargs)
    assert job is None
    assert reason == "invalid_job_url"


def test_build_job_posting_missing_location(valid_job_kwargs):
    kwargs = dict(valid_job_kwargs)
    kwargs["location"] = ""
    job, reason = build_job_posting(kwargs)
    assert job is None
    assert reason == "invalid_location"


def test_description_is_truncated(valid_job_kwargs):
    kwargs = dict(valid_job_kwargs)
    kwargs["description"] = "x" * 25_000
    job, reason = build_job_posting(kwargs)
    assert reason is None
    assert len(job.description) == 20_000

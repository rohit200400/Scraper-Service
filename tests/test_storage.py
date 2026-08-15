import json

from scraper.models.job_posting import JobPosting
from scraper.utils.storage import save_jobs


def _read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_save_jobs_writes_jsonl_with_expected_path_and_content(tmp_path, valid_job_kwargs):
    job = JobPosting(**valid_job_kwargs)

    file_path = save_jobs([job], "remoteok", base_dir=tmp_path, run_date=job.scraped_at.date())

    assert file_path.name == "jobs.jsonl"
    assert file_path.parent.name == "remoteok"
    assert file_path.parent.parent.name == job.scraped_at.date().strftime("%Y-%m-%d")

    rows = _read_jsonl(file_path)
    assert len(rows) == 1
    assert rows[0]["title"] == job.title
    assert rows[0]["job_hash"] == job.job_hash


def test_save_jobs_appends_across_multiple_calls_same_day(tmp_path, valid_job_kwargs):
    job1 = JobPosting(**valid_job_kwargs)
    job2 = JobPosting(**{**valid_job_kwargs, "title": "Second Job Title"})
    run_date = job1.scraped_at.date()

    save_jobs([job1], "remoteok", base_dir=tmp_path, run_date=run_date)
    file_path = save_jobs([job2], "remoteok", base_dir=tmp_path, run_date=run_date)

    rows = _read_jsonl(file_path)
    assert len(rows) == 2
    assert {row["title"] for row in rows} == {job1.title, job2.title}


def test_save_jobs_rejects_blank_source_name(tmp_path, valid_job_kwargs):
    job = JobPosting(**valid_job_kwargs)
    try:
        save_jobs([job], "  ", base_dir=tmp_path)
        assert False, "expected ValueError"
    except ValueError:
        pass

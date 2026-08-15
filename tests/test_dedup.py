from scraper.models.job_posting import JobPosting
from scraper.utils.dedup import filter_new_jobs, load_seen_hashes, update_seen_hashes


def test_load_seen_hashes_returns_empty_set_when_missing(tmp_path):
    assert load_seen_hashes("remoteok", root=tmp_path) == set()


def test_update_seen_hashes_persists_and_reloads(tmp_path, valid_job_kwargs):
    job = JobPosting(**valid_job_kwargs)

    update_seen_hashes("remoteok", [job], seen_hashes=set(), root=tmp_path)

    reloaded = load_seen_hashes("remoteok", root=tmp_path)
    assert job.job_hash in reloaded


def test_filter_new_jobs_excludes_already_seen(valid_job_kwargs):
    job = JobPosting(**valid_job_kwargs)

    assert filter_new_jobs([job], seen_hashes={job.job_hash}) == []
    assert filter_new_jobs([job], seen_hashes=set()) == [job]


def test_update_seen_hashes_is_cumulative_across_runs(tmp_path, valid_job_kwargs):
    job1 = JobPosting(**valid_job_kwargs)
    job2 = JobPosting(**{**valid_job_kwargs, "title": "A Different Title"})

    update_seen_hashes("remoteok", [job1], seen_hashes=set(), root=tmp_path)
    seen_after_first_run = load_seen_hashes("remoteok", root=tmp_path)
    update_seen_hashes("remoteok", [job2], seen_hashes=seen_after_first_run, root=tmp_path)

    final = load_seen_hashes("remoteok", root=tmp_path)
    assert final == {job1.job_hash, job2.job_hash}


def test_dedup_index_is_isolated_per_source(tmp_path, valid_job_kwargs):
    job = JobPosting(**valid_job_kwargs)

    update_seen_hashes("remoteok", [job], seen_hashes=set(), root=tmp_path)

    assert job.job_hash in load_seen_hashes("remoteok", root=tmp_path)
    assert job.job_hash not in load_seen_hashes("remotive", root=tmp_path)


def test_load_seen_hashes_respects_max_hashes_limit(tmp_path):
    dedup_file = tmp_path / "remoteok.hashes"
    dedup_file.write_text("\n".join(f"hash_{i}" for i in range(10)) + "\n", encoding="utf-8")

    seen = load_seen_hashes("remoteok", root=tmp_path, max_hashes=3)

    assert seen == {"hash_7", "hash_8", "hash_9"}

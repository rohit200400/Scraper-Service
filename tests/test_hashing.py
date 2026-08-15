import pytest

from scraper.utils.hashing import generate_job_hash


def test_hash_is_deterministic():
    h1 = generate_job_hash("Senior Engineer", "Acme", "https://example.com/job/1")
    h2 = generate_job_hash("Senior Engineer", "Acme", "https://example.com/job/1")
    assert h1 == h2


def test_hash_is_sha256_hex():
    h = generate_job_hash("Senior Engineer", "Acme", "https://example.com/job/1")
    assert len(h) == 64
    int(h, 16)  # raises ValueError if not valid hex


def test_hash_is_case_and_whitespace_insensitive():
    h1 = generate_job_hash("Senior Engineer", "Acme", "https://example.com/job/1")
    h2 = generate_job_hash("  senior engineer  ", "ACME", "HTTPS://EXAMPLE.COM/JOB/1")
    assert h1 == h2


def test_different_inputs_produce_different_hashes():
    h1 = generate_job_hash("Senior Engineer", "Acme", "https://example.com/job/1")
    h2 = generate_job_hash("Junior Engineer", "Acme", "https://example.com/job/1")
    assert h1 != h2


@pytest.mark.parametrize(
    "title, company, job_url",
    [
        ("", "Acme", "https://example.com/job/1"),
        ("Title", "", "https://example.com/job/1"),
        ("Title", "Acme", ""),
    ],
)
def test_missing_fields_raise_value_error(title, company, job_url):
    with pytest.raises(ValueError):
        generate_job_hash(title, company, job_url)

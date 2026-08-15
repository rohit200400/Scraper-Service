"""Persistent cross-run deduplication using each JobPosting's SHA256 job_hash.

Every source keeps a flat, atomically-written file of previously-seen
hashes so daily re-scrapes only persist genuinely new postings instead of
rewriting the same jobs every run.
"""
from pathlib import Path
from typing import List, Optional, Set

from scraper.models.job_posting import JobPosting
from scraper.utils.atomic import atomic_write_text

DEFAULT_DEDUP_ROOT = Path("storage/raw/_dedup")


def _index_path(source_name: str, root: Path) -> Path:
    return root / f"{source_name}.hashes"


def load_seen_hashes(source_name: str, root: Optional[Path] = None) -> Set[str]:
    """Load the set of previously-seen job hashes for a source, if any."""
    path = _index_path(source_name, root or DEFAULT_DEDUP_ROOT)
    if not path.exists():
        return set()
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


def filter_new_jobs(jobs: List[JobPosting], seen_hashes: Set[str]) -> List[JobPosting]:
    """Return only the jobs whose hash is not already in `seen_hashes`."""
    return [job for job in jobs if job.job_hash not in seen_hashes]


def update_seen_hashes(
    source_name: str,
    jobs: List[JobPosting],
    seen_hashes: Set[str],
    root: Optional[Path] = None,
) -> Path:
    """Merge `jobs`' hashes into the persisted index and write it atomically."""
    root = root or DEFAULT_DEDUP_ROOT
    updated = seen_hashes | {job.job_hash for job in jobs}
    content = "\n".join(sorted(updated)) + ("\n" if updated else "")
    return atomic_write_text(_index_path(source_name, root), content)

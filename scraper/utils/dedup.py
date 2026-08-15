"""Persistent cross-run deduplication using each JobPosting's SHA256 job_hash.

Every source keeps a flat, atomically-written file of previously-seen
hashes so daily re-scrapes only persist genuinely new postings instead of
rewriting the same jobs every run.

Safety guarantees:
- Path components validated
- Hashes updated ONLY after successful storage
- No dedup update on storage failure
"""
from pathlib import Path
from collections import deque
from typing import List, Optional, Set

from scraper.models.job_posting import JobPosting
from scraper.utils.atomic import atomic_write_text
from scraper.utils.safe_path import validate_source_name

DEFAULT_DEDUP_ROOT = Path("storage/raw/_dedup")
DEFAULT_MAX_SEEN_HASHES = 500_000


class DedupError(Exception):
    """Raised when dedup operations fail."""
    pass


def _index_path(source_name: str, root: Path) -> Path:
    """Get dedup index path with validation."""
    try:
        validated_source = validate_source_name(source_name)
    except Exception as e:
        raise DedupError(f"Invalid source_name '{source_name}': {e}")

    # Extension is controlled by code; source part is validated above.
    return Path(root) / f"{validated_source}.hashes"


def load_seen_hashes(
    source_name: str,
    root: Optional[Path] = None,
    max_hashes: int = DEFAULT_MAX_SEEN_HASHES,
) -> Set[str]:
    """Load the set of previously-seen job hashes for a source, if any.
    
    Args:
        source_name: Source identifier (validated)
        root: Dedup root directory
        max_hashes: Maximum hashes to keep in memory from the tail of the index file
        
    Returns:
        Set of previously seen hashes
        
    Raises:
        DedupError: If path validation fails
    """
    path = _index_path(source_name, root or DEFAULT_DEDUP_ROOT)
    if not path.exists():
        return set()

    if max_hashes < 1:
        return set()

    try:
        # Keep only the most recent max_hashes lines to bound memory usage.
        recent_lines = deque(maxlen=max_hashes)
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                value = line.strip()
                if value:
                    recent_lines.append(value)
        return set(recent_lines)
    except Exception as e:
        raise DedupError(f"Failed to load dedup hashes from {path}: {e}")


def filter_new_jobs(jobs: List[JobPosting], seen_hashes: Set[str]) -> List[JobPosting]:
    """Return only the jobs whose hash is not already in `seen_hashes`.
    
    Args:
        jobs: Jobs to filter
        seen_hashes: Set of previously seen hashes
        
    Returns:
        List of new jobs
    """
    return [job for job in jobs if job.job_hash not in seen_hashes]


def update_seen_hashes(
    source_name: str,
    jobs: List[JobPosting],
    seen_hashes: Set[str],
    root: Optional[Path] = None,
) -> Path:
    """Merge `jobs`' hashes into the persisted index and write it atomically.
    
    IMPORTANT: This should ONLY be called after successful storage write.
    Do not update dedup if storage failed.
    
    Args:
        source_name: Source identifier (validated)
        jobs: Jobs to add to dedup index
        seen_hashes: Existing hashes set
        root: Dedup root directory
        
    Returns:
        Path to written dedup file
        
    Raises:
        DedupError: If operation fails
    """
    root = root or DEFAULT_DEDUP_ROOT
    updated = seen_hashes | {job.job_hash for job in jobs}
    content = "\n".join(sorted(updated)) + ("\n" if updated else "")
    
    try:
        return atomic_write_text(_index_path(source_name, root), content)
    except Exception as e:
        raise DedupError(f"Failed to update dedup hashes: {e}")

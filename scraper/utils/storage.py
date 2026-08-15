"""Persist scraped job postings as raw JSONL files on the local filesystem.

Layout:
    storage/raw/YYYY-MM-DD/<source_name>/jobs.jsonl

JSON Lines (one job object per line) is used instead of a single JSON array
so files can be streamed/appended without loading the whole day's output
into memory. Each call appends its jobs to the day's file and rewrites it
atomically, so multiple runs on the same day accumulate rather than
clobber one another.

Storage safety:
- All path components validated against path traversal
- JSONL files verified before committing
- Corruption detection on load
"""
import json
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional

from config.settings import get_settings
from scraper.models.job_posting import JobPosting
from scraper.utils.atomic import atomic_write_text
from scraper.utils.logger import logger
from scraper.utils.safe_path import safe_path_join, validate_source_name


class StorageError(ValueError):
    """Raised when storage operations fail."""
    pass


def verify_jsonl_file(file_path: Path) -> bool:
    """Verify a JSONL file is not corrupted.
    
    Checks:
    - File is readable
    - All lines are valid JSON
    - No truncated entries
    
    Args:
        file_path: Path to JSONL file
        
    Returns:
        True if file is valid
        
    Raises:
        StorageError: If file is corrupted
    """
    if not file_path.exists():
        return True  # Empty file is valid
    
    try:
        content = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise StorageError(f"Failed to read JSONL file {file_path}: {e}")
    
    if not content.strip():
        return True  # Empty file is valid
    
    lines = content.strip().split("\n")
    for i, line in enumerate(lines):
        if not line.strip():
            continue  # Skip empty lines
        
        try:
            json.loads(line)
        except json.JSONDecodeError as e:
            raise StorageError(
                f"Corrupted JSONL at {file_path} line {i+1}: {e}\n"
                f"Content: {line[:100]}..."
            )
    
    return True


def save_jobs(
    jobs: List[JobPosting],
    source_name: str,
    base_dir: Optional[Path] = None,
    run_date: Optional[date] = None,
) -> Path:
    """Append jobs to storage/raw/<date>/<source_name>/jobs.jsonl atomically.
    
    Safety guarantees:
    - Path components validated
    - Existing file verified before modification
    - New content verified before write
    - Atomic write to prevent corruption
    
    Args:
        jobs: Jobs to persist
        source_name: Source identifier (validated)
        base_dir: Storage base directory
        run_date: Date for storage (default: today)
        
    Returns:
        Path to written file
        
    Raises:
        StorageError: If storage fails
    """
    # Validate source name
    try:
        validate_source_name(source_name)
    except Exception as e:
        raise StorageError(f"Invalid source_name '{source_name}': {e}")

    settings = get_settings()
    root = Path(base_dir) if base_dir is not None else settings.storage_root
    day = run_date or datetime.now().date()

    # Build path safely
    try:
        target_dir = safe_path_join(root, day.strftime("%Y-%m-%d"), source_name)
    except Exception as e:
        raise StorageError(f"Failed to build storage path: {e}")
    
    file_path = target_dir / "jobs.jsonl"

    # Verify existing file if present
    if file_path.exists():
        try:
            verify_jsonl_file(file_path)
            existing = file_path.read_text(encoding="utf-8")
        except StorageError as e:
            logger.bind(path=str(file_path)).error(f"jsonl_corruption_detected {e}")
            raise
        except Exception as e:
            raise StorageError(f"Failed to read existing JSONL file {file_path}: {e}")
    else:
        existing = ""

    # Build new content
    try:
        content = existing
        if jobs:
            if content and not content.endswith("\n"):
                content += "\n"
            content += "\n".join(job.model_dump_json() for job in jobs) + "\n"
    except Exception as e:
        raise StorageError(f"Failed to serialize jobs to JSON: {e}")

    # Verify new content before writing
    if content.strip():
        try:
            # Write to temp file first and verify
            import tempfile
            import os
            fd, tmp_path = tempfile.mkstemp(prefix=".verify_", suffix=".jsonl")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(content)
                verify_jsonl_file(Path(tmp_path))
            finally:
                os.remove(tmp_path)
        except StorageError:
            raise
        except Exception as e:
            raise StorageError(f"Content verification failed: {e}")

    # Write atomically
    try:
        return atomic_write_text(file_path, content)
    except Exception as e:
        raise StorageError(f"Atomic write to {file_path} failed: {e}")

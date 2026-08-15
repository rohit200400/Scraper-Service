"""Data profiling tool for validating collector quality.

Generates comprehensive reports on collected job postings:
- Jobs per source
- Jobs per company
- Job title distribution
- Skills distribution
- Duplicate rates
- Rejection rates
"""
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.settings import get_settings
from scraper.utils.logger import logger


class DataProfiler:
    """Analyzes collected job data for quality metrics."""

    def __init__(self, storage_root: Optional[Path] = None):
        """Initialize profiler with storage directory.
        
        Args:
            storage_root: Storage root directory (default from settings)
        """
        self.storage_root = storage_root or get_settings().storage_root
        self.jobs: List[Dict[str, Any]] = []
        self.metrics: Dict[str, Any] = {}

    def load_jobs_from_date(self, date_str: str) -> int:
        """Load all jobs from a specific date (YYYY-MM-DD).
        
        Args:
            date_str: Date string in YYYY-MM-DD format
            
        Returns:
            Number of jobs loaded
        """
        date_dir = self.storage_root / date_str
        if not date_dir.exists():
            logger.warning(f"Date directory not found: {date_dir}")
            return 0

        self.jobs = []
        count = 0
        for source_dir in date_dir.iterdir():
            if not source_dir.is_dir():
                continue

            jsonl_path = source_dir / "jobs.jsonl"
            if not jsonl_path.exists():
                continue

            try:
                with open(jsonl_path, "r", encoding="utf-8") as f:
                    for line in f:
                        if not line.strip():
                            continue
                        try:
                            job = json.loads(line)
                            self.jobs.append(job)
                            count += 1
                        except json.JSONDecodeError:
                            logger.warning(f"Failed to parse JSON in {jsonl_path}")
                            continue
            except Exception as e:
                logger.warning(f"Failed to read {jsonl_path}: {e}")
                continue

        return count

    def generate_profile(self) -> Dict[str, Any]:
        """Generate comprehensive data profile.
        
        Returns:
            Dictionary with profile metrics
        """
        if not self.jobs:
            return {"error": "No jobs loaded"}

        profile: Dict[str, Any] = {
            "generated_at": datetime.now().isoformat(),
            "total_jobs": len(self.jobs),
        }

        # Jobs by source
        sources = Counter(job.get("source") for job in self.jobs)
        profile["jobs_by_source"] = dict(sources)

        # Jobs by company
        companies = Counter(job.get("company") for job in self.jobs)
        profile["jobs_by_company"] = dict(sorted(
            companies.items(),
            key=lambda x: x[1],
            reverse=True
        )[:20])  # Top 20

        # Jobs by source type
        source_types = Counter(job.get("source_type") for job in self.jobs)
        profile["jobs_by_source_type"] = dict(source_types)

        # Top job titles
        titles = Counter(job.get("title") for job in self.jobs)
        profile["top_titles"] = dict(sorted(
            titles.items(),
            key=lambda x: x[1],
            reverse=True
        )[:20])  # Top 20

        # Top skills
        all_skills = []
        for job in self.jobs:
            skills = job.get("skills", [])
            if isinstance(skills, list):
                all_skills.extend(skills)
        skills_counter = Counter(all_skills)
        profile["top_skills"] = dict(sorted(
            skills_counter.items(),
            key=lambda x: x[1],
            reverse=True
        )[:20])  # Top 20

        # Location distribution
        locations = Counter(job.get("location") for job in self.jobs)
        profile["top_locations"] = dict(sorted(
            locations.items(),
            key=lambda x: x[1],
            reverse=True
        )[:20])  # Top 20

        # Salary presence
        jobs_with_salary = sum(1 for job in self.jobs if job.get("salary"))
        profile["jobs_with_salary"] = jobs_with_salary
        profile["salary_coverage"] = f"{100 * jobs_with_salary / len(self.jobs):.1f}%"

        # Posted date distribution
        jobs_with_posted_date = sum(1 for job in self.jobs if job.get("posted_date"))
        profile["jobs_with_posted_date"] = jobs_with_posted_date
        profile["posted_date_coverage"] = f"{100 * jobs_with_posted_date / len(self.jobs):.1f}%"

        # Deduplication stats
        hashes = [job.get("job_hash") for job in self.jobs]
        unique_hashes = len(set(hashes))
        duplicates = len(hashes) - unique_hashes
        profile["unique_jobs_by_hash"] = unique_hashes
        profile["potential_duplicates"] = duplicates
        profile["uniqueness_rate"] = f"{100 * unique_hashes / len(self.jobs):.1f}%"

        # Description coverage
        jobs_with_description = sum(1 for job in self.jobs if job.get("description"))
        profile["jobs_with_description"] = jobs_with_description
        profile["description_coverage"] = f"{100 * jobs_with_description / len(self.jobs):.1f}%"

        self.metrics = profile
        return profile

    def generate_rejection_stats(self, rejection_root: Optional[Path] = None) -> Dict[str, Any]:
        """Generate statistics on rejected records.
        
        Args:
            rejection_root: Root directory for rejected records
            
        Returns:
            Dictionary with rejection statistics
        """
        if rejection_root is None:
            rejection_root = self.storage_root.parent / "rejected"

        if not rejection_root.exists():
            return {"error": "Rejected directory not found"}

        rejected_jobs = []
        for source_dir in rejection_root.iterdir():
            if not source_dir.is_dir():
                continue

            for rejected_file in source_dir.glob("**/*.json"):
                try:
                    with open(rejected_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        rejected_jobs.extend(data if isinstance(data, list) else [data])
                except Exception as e:
                    logger.warning(f"Failed to read {rejected_file}: {e}")
                    continue

        if not rejected_jobs:
            return {"total_rejected": 0, "rejection_reasons": {}}

        # Analyze rejection reasons
        reasons = Counter(job.get("reason") for job in rejected_jobs)

        return {
            "total_rejected": len(rejected_jobs),
            "rejection_reasons": dict(reasons),
            "rejection_by_source": dict(Counter(
                job.get("record", {}).get("source")
                for job in rejected_jobs
            )),
        }

    def print_summary(self) -> None:
        """Print human-readable profile summary."""
        if not self.metrics:
            print("No metrics available. Run generate_profile() first.")
            return

        print("\n" + "=" * 80)
        print("DATA QUALITY PROFILE")
        print("=" * 80)
        print(f"\nGenerated: {self.metrics.get('generated_at')}")
        print(f"Total Jobs: {self.metrics.get('total_jobs'):,}")

        print("\n" + "-" * 80)
        print("COVERAGE")
        print("-" * 80)
        print(f"  With Salary: {self.metrics.get('salary_coverage')}")
        print(f"  With Posted Date: {self.metrics.get('posted_date_coverage')}")
        print(f"  With Description: {self.metrics.get('description_coverage')}")

        print("\n" + "-" * 80)
        print("DEDUPLICATION")
        print("-" * 80)
        print(f"  Unique Jobs: {self.metrics.get('unique_jobs_by_hash'):,}")
        print(f"  Potential Duplicates: {self.metrics.get('potential_duplicates'):,}")
        print(f"  Uniqueness Rate: {self.metrics.get('uniqueness_rate')}")

        print("\n" + "-" * 80)
        print("BY SOURCE")
        print("-" * 80)
        for source, count in sorted(
            self.metrics.get("jobs_by_source", {}).items(),
            key=lambda x: x[1],
            reverse=True
        ):
            print(f"  {source}: {count:,}")

        print("\n" + "-" * 80)
        print("BY SOURCE TYPE")
        print("-" * 80)
        for source_type, count in self.metrics.get("jobs_by_source_type", {}).items():
            print(f"  {source_type}: {count:,}")

        print("\n" + "-" * 80)
        print("TOP 10 COMPANIES")
        print("-" * 80)
        for company, count in list(
            self.metrics.get("jobs_by_company", {}).items()
        )[:10]:
            print(f"  {company}: {count:,}")

        print("\n" + "-" * 80)
        print("TOP 10 JOB TITLES")
        print("-" * 80)
        for title, count in list(
            self.metrics.get("top_titles", {}).items()
        )[:10]:
            print(f"  {title}: {count}")

        print("\n" + "=" * 80)


def profile_data(date_str: str, output_json: Optional[Path] = None) -> Dict[str, Any]:
    """Generate data profile for a specific date.
    
    Args:
        date_str: Date string in YYYY-MM-DD format
        output_json: Optional path to write JSON profile
        
    Returns:
        Dictionary with profile metrics
    """
    profiler = DataProfiler()
    count = profiler.load_jobs_from_date(date_str)
    logger.info(f"Loaded {count} jobs from {date_str}")

    profile = profiler.generate_profile()
    profiler.print_summary()

    if output_json:
        with open(output_json, "w") as f:
            json.dump(profile, f, indent=2, default=str)
        logger.info(f"Profile written to {output_json}")

    return profile


if __name__ == "__main__":
    import sys
    from datetime import datetime, timedelta

    if len(sys.argv) < 2:
        # Default to yesterday
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        date_to_profile = yesterday
    else:
        date_to_profile = sys.argv[1]

    profile_data(date_to_profile)

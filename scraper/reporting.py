"""Diagnostic quality-score reports, built from a source's historical health records.

Layout:
    storage/reports/<source_name>.json
"""
import json
from pathlib import Path
from typing import Dict, List, Optional

from scraper.utils.atomic import atomic_write_text
from scraper.utils.health import DEFAULT_HEALTH_ROOT

DEFAULT_REPORTS_ROOT = Path("storage/reports")


def _load_health_records(source: str, root: Path, company: Optional[str] = None) -> List[dict]:
    source_dir = root / source
    if company:
        source_dir = source_dir / company
    if not source_dir.exists():
        return []
    records = []
    for file_path in sorted(source_dir.glob("*.json")):
        try:
            records.append(json.loads(file_path.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            continue
    return records


def generate_report(source: str, health_root: Optional[Path] = None, company: Optional[str] = None) -> Dict:
    """Compute a diagnostic quality-score report for a source from its health history."""
    health_root = health_root or DEFAULT_HEALTH_ROOT
    records = _load_health_records(source, health_root, company=company)

    if not records:
        report = {
            "source": source,
            "last_success": None,
            "success_rate": "0%",
            "records_collected": 0,
            "validation_failures": 0,
            "health": "unknown",
        }
        if company:
            report["company"] = company
        return report

    successes = [r for r in records if r.get("status") == "success"]
    last_success = max((r["timestamp"] for r in successes), default=None)
    success_rate = round(100 * len(successes) / len(records))
    records_collected = sum(r.get("new_jobs", 0) for r in records)
    validation_failures = sum(r.get("validation_failures", 0) for r in records)

    if success_rate >= 90:
        health = "healthy"
    elif success_rate >= 50:
        health = "degraded"
    else:
        health = "unhealthy"

    report = {
        "source": source,
        "last_success": last_success,
        "success_rate": f"{success_rate}%",
        "records_collected": records_collected,
        "validation_failures": validation_failures,
        "health": health,
    }
    if company:
        report["company"] = company
        report["source_type"] = records[-1].get("source_type", "ats")
    return report


def generate_company_report(
    company: str, source: str, source_type: str, health_root: Optional[Path] = None
) -> Dict:
    """Compute a diagnostic report for one configured company/source pair."""
    report = generate_report(source, health_root=health_root, company=company)
    report["company"] = company
    report["source_type"] = source_type
    return report


def save_report(source: str, root: Optional[Path] = None, health_root: Optional[Path] = None) -> Path:
    """Generate and persist a diagnostic report for a source."""
    root = root or DEFAULT_REPORTS_ROOT
    report = generate_report(source, health_root=health_root)
    return atomic_write_text(root / f"{source}.json", json.dumps(report, indent=2, default=str))


def save_company_report(
    company: str,
    source: str,
    source_type: str,
    root: Optional[Path] = None,
    health_root: Optional[Path] = None,
) -> Path:
    """Generate and persist a diagnostic report for a configured company."""
    root = root or DEFAULT_REPORTS_ROOT
    report = generate_company_report(company, source, source_type, health_root=health_root)
    return atomic_write_text(root / "companies" / f"{company}.json", json.dumps(report, indent=2, default=str))


def generate_all_reports(
    sources: List[str], root: Optional[Path] = None, health_root: Optional[Path] = None
) -> List[Path]:
    """Generate and persist reports for multiple sources; returns the written paths."""
    return [save_report(source, root=root, health_root=health_root) for source in sources]

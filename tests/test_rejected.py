import json

from scraper.utils.rejected import save_rejected_records


def test_save_rejected_records_writes_jsonl(tmp_path):
    records = [{"reason": "invalid_title", "record": {"title": "", "company": "Acme"}}]

    path = save_rejected_records("remoteok", records, base_dir=tmp_path)

    assert path.name == "rejected.jsonl"
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 1
    assert lines[0]["reason"] == "invalid_title"


def test_save_rejected_records_appends_across_calls(tmp_path):
    save_rejected_records("remoteok", [{"reason": "invalid_title", "record": {}}], base_dir=tmp_path)
    path = save_rejected_records("remoteok", [{"reason": "invalid_company", "record": {}}], base_dir=tmp_path)

    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 2
    assert {line["reason"] for line in lines} == {"invalid_title", "invalid_company"}

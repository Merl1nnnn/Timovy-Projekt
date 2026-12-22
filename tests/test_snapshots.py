import json
import sqlite3

import pytest

from app.evidence_validator import validate_record
from storage.snapshots import load, save, with_inventory
from tests.test_parser import FakeClient

DAY1 = "2026-11-13T10:00:00Z"
DAY2 = "2026-11-14T10:00:00Z"
DAY3 = "2026-11-15T10:00:00Z"
JOB = {"site": "profesia", "id": "1", "title": "Java developer", "low_confidence": False, "scraped_at": DAY1}
ENTRY = JOB | {"first_seen": DAY1, "last_seen": DAY1, "removed_at": None}


def inventory(index, at, jobs=None):
    rows = with_inventory([JOB] if jobs is None else jobs, index, at)
    return {"dataset_kind": "real", "snapshot_kind": "inventory", "generated_at": at, "jobs": rows}


def test_removed_returned_backfilled_and_replayed(tmp_path):
    db = tmp_path / "test.db"
    first = inventory([ENTRY], DAY1)
    first_id = save(first, db)
    assert save(first, db) == first_id
    changed = JOB | {"salary_min": 2500, "scraped_at": DAY3}
    third = inventory([ENTRY | {"last_seen": DAY3, "scraped_at": DAY3}], DAY3, [changed])
    save(third, db)
    save(inventory([ENTRY | {"removed_at": DAY2}], DAY2), db)
    latest = load(db, history=True)
    assert latest["jobs"][0]["salary_min"] == 2500
    assert latest["jobs"][0]["first_seen"] == DAY1
    assert [len(row["jobs"]) for row in latest["snapshot_history"]] == [1, 0]
    assert load(db, first_id)["jobs"] == first["jobs"]
    with pytest.raises(LookupError):
        load(db, "missing")
    with sqlite3.connect(db) as reader:
        assert reader.execute("SELECT COUNT(*) FROM versions").fetchone()[0] == 2


def test_sample_cannot_create_fake_activity(tmp_path):
    db = tmp_path / "jobs.db"
    sample = inventory([ENTRY], DAY1) | {"snapshot_kind": "sample"}
    save(sample, db)
    assert "snapshot_history" not in load(db, history=True)
    save(inventory([ENTRY], DAY2), db)
    assert load(db, history=True)["snapshot_history"] == []


@pytest.mark.parametrize("index", [[], [ENTRY, ENTRY], [ENTRY | {"id": "2"}],
                                    [ENTRY | {"scraped_at": DAY2}], [ENTRY | {"removed_at": DAY3}]])
def test_bad_inventory_cannot_replace_snapshot(index):
    with pytest.raises(ValueError):
        inventory(index, DAY2)


CLAIM = {"low_confidence": False, "required_skills": ["Java"], "skill_evidence": {"Java": "Java needed"}}
OK = {"id": "s0", "verdict": "supported", "confidence": 0.95, "evidence": "Java needed"}


@pytest.mark.parametrize("items", [[], [OK, OK], [OK | {"id": "invented"}], [OK | {"evidence": "fabricated"}],
                                  [OK | {"confidence": 0.5}], [OK | {"verdict": "uncertain"}]])
def test_invalid_validator_output_goes_to_review(items):
    result = validate_record(FakeClient([json.dumps({"items": items})]), CLAIM, "Java needed")
    assert result["review_required"] and result["validation_status"] == "review"


def test_second_pass_record_offsets_and_respects_rules():
    def validate(record):
        return validate_record(FakeClient([json.dumps({"items": [OK]})]), record, "SK Java needed")

    result = validate(CLAIM)
    assert result["validation_status"] == "validated"
    assert result["validation_spans"] == {"s0": {"start": 3, "end": 14}}
    assert validate(CLAIM | {"low_confidence": True})["review_required"]

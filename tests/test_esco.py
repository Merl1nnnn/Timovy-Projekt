"""Tests for skills/esco.py with a fake ESCO API (no network)."""

import csv
from pathlib import Path

import pytest

from skills.dictionary import COLUMNS, Dictionary
from skills.esco import REVIEW_COLUMNS, VERSION, Esco, apply_review, match, suggest

PYTHON = "http://data.europa.eu/esco/skill/ccd0a1d9-afda-43d9-b901-96344886e14d"
PROGRAMMING = "http://data.europa.eu/esco/skill/21d2f96d-35f7-4e3f-9745-c533d2dd6e97"
SQL = "http://data.europa.eu/esco/skill/598de5b0-5b58-4ea7-8058-a4bc4d18c742"
VIRTUAL = "http://data.europa.eu/esco/skill/7f3d7d6b-1a3c-4d8e-9b8a-0c1d2e3f4a5b"
SKILLS = {
    PYTHON: ("Python (computer programming)", "Python (počítačové programovanie)", ["Python 3K"]),
    PROGRAMMING: ("computer programming", "počítačové programovanie", ["Bash", "coding"]),
    SQL: ("SQL", "SQL", []),
    VIRTUAL: ("manage ICT virtualisation environments", "spravovať virtualizačné prostredia", []),
}
SEARCH = {"Python": [PROGRAMMING, PYTHON], "Bash": [PROGRAMMING], "SQL": [SQL], "Kubernetes": [VIRTUAL],
          "Terraform": []}

ROWS = ["Python|Python|map|technology||||", "Bash|Bash|map|technology||||", "SQL|SQL|map|technology||||",
        "Kubernetes|Kubernetes|map|technology||||", "Terraform|Terraform|map|technology||||",
        "IT|IT|map|generic||||", f"Java|Java|map|technology||{SQL}||"]
D = Dictionary([dict(zip(COLUMNS, line.split("|"))) for line in ROWS])


def fake_api(calls: list[tuple[str, dict[str, str]]]):
    def fetch(path: str, params: dict[str, str]) -> dict:
        calls.append((path, params))
        assert params["selectedVersion"] == VERSION
        if path == "search":
            return {"_embedded": {"results": [{"uri": uri} for uri in SEARCH[params["text"]]]}}
        en, sk, alt = SKILLS[params["uri"]]
        return {"preferredLabel": {"en": en, "sk": sk}, "alternativeLabel": {"en": alt}}
    return fetch


def posting(*names: str) -> dict:
    return {"skills_raw": [{"raw": n, "skill": n, "status": "kept", "list": "required", "quote": n} for n in names]}


RECORDS = [posting("Python", "SQL", "Bash", "Kubernetes", "Terraform", "IT", "Java"), posting("Python", "SQL"),
           posting("Python")]


def test_suggestions_prefer_exact_names_and_only_prefill_good_matches(tmp_path: Path) -> None:
    calls: list = []
    esco = Esco(fake_api(calls), cache_path=tmp_path / "cache.json", pause=0)
    rows = {r["canonical"]: r for r in suggest(RECORDS, D, esco, top=10)}
    assert list(rows) == ["Python", "SQL", "Bash", "Kubernetes", "Terraform"]  # by postings; no generic, no linked
    assert (rows["Python"]["esco_uri"], rows["Python"]["match"], rows["Python"]["postings"]) == (PYTHON, "exact", 3)
    assert rows["Python"]["label_sk"] == "Python (počítačové programovanie)"
    assert "computer programming" in rows["Python"]["others"]
    assert (rows["Bash"]["esco_uri"], rows["Bash"]["match"]) == (PROGRAMMING, "alternative")
    assert (rows["Kubernetes"]["esco_uri"], rows["Kubernetes"]["match"]) == ("", "partial")  # shown, not chosen
    assert VIRTUAL in rows["Kubernetes"]["others"]
    assert (rows["Terraform"]["esco_uri"], rows["Terraform"]["match"]) == ("", "none found")
    assert all(r["decision"] == "" for r in rows.values())
    # A second run is served from the cache
    again = Esco(fake_api(calls := []), cache_path=tmp_path / "cache.json", pause=0)
    suggest(RECORDS, D, again, top=10)
    assert calls == []


@pytest.mark.parametrize("name, label, alternatives, expected", [
    ("Python", "Python (computer programming)", [], "exact"), ("sql", "SQL", [], "exact"),
    ("Bash", "computer programming", ["Bash"], "alternative"), ("Docker", "manage ICT virtualisation", [], "partial"),
])
def test_match(name: str, label: str, alternatives: list[str], expected: str) -> None:
    assert match(name, {"en": label, "alt": alternatives}) == expected


def write(tmp_path: Path, rows: list[dict[str, str]]) -> tuple[Path, Path]:
    review = tmp_path / "esco.csv"
    with review.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=REVIEW_COLUMNS, delimiter=";")  # as Excel saves it here
        writer.writeheader()
        writer.writerows({c: "" for c in REVIEW_COLUMNS} | row for row in rows)
    dictionary = tmp_path / "dictionary.csv"
    with dictionary.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\r\n")
        writer.writeheader()
        writer.writerows(dict(zip(COLUMNS, line.split("|"))) for line in ROWS)
    return review, dictionary


def test_apply_links_accepted_rows_only(tmp_path: Path) -> None:
    review, dictionary = write(tmp_path, [
        {"canonical": "Python", "decision": "yes", "esco_uri": PYTHON},
        {"canonical": "Bash", "decision": "", "esco_uri": PROGRAMMING},       # not decided
        {"canonical": "Terraform", "decision": "none"},
        {"canonical": "Java", "decision": "YES", "esco_uri": SQL},            # the same link again: no change
    ])
    before = dictionary.read_bytes()
    assert apply_review(review, dictionary, dry_run=True) == {"linked": 1, "none": 1}
    assert dictionary.read_bytes() == before
    assert apply_review(review, dictionary) == {"linked": 1, "none": 1}
    d = Dictionary.load(dictionary)
    assert (d.skills["Python"].esco_uri, d.skills["Bash"].esco_uri) == (PYTHON, None)
    text = dictionary.read_bytes()
    assert text.count(b"\r\n") == text.count(b"\n")  # line endings kept
    assert apply_review(review, dictionary) == {"linked": 0, "none": 1}


@pytest.mark.parametrize("row, message", [
    ({"canonical": "Nowhere", "decision": "yes", "esco_uri": PYTHON}, "not a canonical skill"),
    ({"canonical": "Python", "decision": "maybe", "esco_uri": PYTHON}, "not yes or none"),
    ({"canonical": "Python", "decision": "yes", "esco_uri": "https://esco.example/python"}, "not an ESCO skill URI"),
    ({"canonical": "Java", "decision": "yes", "esco_uri": PYTHON}, "already links"),
])
def test_a_wrong_decision_writes_nothing(tmp_path: Path, row: dict[str, str], message: str) -> None:
    review, dictionary = write(tmp_path, [{"canonical": "SQL", "decision": "yes", "esco_uri": SQL}, row])
    before = dictionary.read_bytes()
    with pytest.raises(ValueError, match=message):
        apply_review(review, dictionary)
    assert dictionary.read_bytes() == before

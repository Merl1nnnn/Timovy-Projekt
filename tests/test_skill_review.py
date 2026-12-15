"""Tests for skills/review.py: suggestions for unknown skill names and applying a person's decisions."""

import csv
from pathlib import Path

import pytest

from skills.dictionary import COLUMNS, Dictionary
from skills.review import REVIEW_COLUMNS, apply_review, read_review, suggest, write_review

ROWS = [
    "SAP|SAP|map|technology||||", "Kubernetes|Kubernetes|map|technology||||",
    "OpenShift|OpenShift|map|technology||||", "MQ|MQ|map|technology||||", "LLM|LLM|map|method||||",
    "Windows Server|Windows Server|map|technology||||", "OpenAI|OpenAI|map|technology||||",
    "Security|Security|map|domain||||", "Virtualization|Virtualization|map|domain||||",
    "RAG|RAG|map|method||||", "RAG-based systems|RAG|map||||x|", "IT|IT|map|generic||||",
]


def rows(lines: list[str]) -> list[dict[str, str]]:
    return [dict(zip(COLUMNS, line.split("|"))) for line in lines]


D = Dictionary(rows(ROWS))


def posting(*names: str) -> dict:
    return {"skills_raw": [{"raw": n, "skill": n, "status": "kept", "list": "required", "quote": f"q {n}"}
                           for n in names]}


def by_raw(records: list[dict]) -> dict[str, dict]:
    return {r["raw"]: r for r in suggest(records, D)}


def test_suggestions_explain_themselves_and_decide_nothing() -> None:
    got = by_raw([posting("IBM MQ", "Kubernetes/OpenShift", "LLMs", "MQ systémov", "Windows serverov",
                          "SAP MM", "Brand New Tool", "SAP")])  # SAP is known: not in the review
    assert "SAP" not in got
    assert all(r["decision"] == "" for r in got.values())
    assert (got["IBM MQ"]["canonical"], got["IBM MQ"]["hint"]) == ("MQ", "alias: the same as MQ without the vendor")
    assert got["Kubernetes/OpenShift"]["canonical"] == "Kubernetes;OpenShift"
    assert got["LLMs"]["canonical"] == "LLM"
    assert got["MQ systémov"]["canonical"] == "MQ"
    assert got["Windows serverov"]["canonical"] == "Windows Server"
    assert (got["SAP MM"]["parent"], got["SAP MM"]["type"]) == ("SAP", "technology")
    assert (got["Brand New Tool"]["canonical"], got["Brand New Tool"]["hint"]) == ("Brand New Tool", "new")


def test_close_spellings_that_are_other_names_are_not_suggested() -> None:
    got = by_raw([posting("OpenAPI", "Security+", "RNG-based systems", "IT recruitment")])
    assert {r["hint"] for r in got.values()} == {"new"}  # not OpenAI, Security, RAG
    assert got["IT recruitment"]["parent"] == ""        # IT is generic, not a technology to sit under


def test_spellings_of_one_unknown_name_are_grouped_most_frequent_first() -> None:
    got = suggest([posting("Hyper-V"), posting("Hyper-V", "Microsoft Hyper-V")], D)
    assert [(r["raw"], r["postings"], r["canonical"]) for r in got] == [
        ("Hyper-V", 2, "Hyper-V"), ("Microsoft Hyper-V", 1, "Hyper-V")]
    assert got[1]["hint"] == "alias: another spelling of Hyper-V"


def review_file(tmp_path: Path, decided: list[dict[str, str]], delimiter: str = ",") -> Path:
    path = tmp_path / "review.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=REVIEW_COLUMNS, delimiter=delimiter)
        writer.writeheader()
        for row in decided:
            writer.writerow({c: "" for c in REVIEW_COLUMNS} | row)
    return path


def dictionary_file(tmp_path: Path) -> Path:
    path = tmp_path / "dictionary.csv"
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows(ROWS))
    return path


DECIDED = [
    {"raw": "Microsoft Hyper-V", "decision": "alias", "canonical": "Hyper-V"},  # points to a skill made below
    {"raw": "Hyper-V", "decision": "new", "canonical": "Hyper-V", "type": "technology", "parent": "Virtualization"},
    {"raw": "SAP MM", "decision": "New", "canonical": "SAP MM", "type": "technology", "parent": "SAP"},
    {"raw": "Kubernetes/OpenShift", "decision": "split", "canonical": "Kubernetes;OpenShift"},
    {"raw": "IT recruitment", "decision": "drop", "note": "an HR topic"},
    {"raw": "Later", "decision": "", "canonical": "Later"},  # not decided yet: left out
]


@pytest.mark.parametrize("delimiter", [",", ";"])  # Excel in Slovak or Ukrainian saves with ";"
def test_apply_adds_decided_rows_and_is_idempotent(tmp_path: Path, delimiter: str) -> None:
    dictionary_path = dictionary_file(tmp_path)
    review = review_file(tmp_path, DECIDED, delimiter)
    assert apply_review(review, dictionary_path, dry_run=True)["added"] == 5
    assert len(Dictionary.load(dictionary_path).entries) == len(ROWS)  # dry run wrote nothing
    result = apply_review(review, dictionary_path)
    assert (result["added"], result["already"]) == (5, 0)
    d = Dictionary.load(dictionary_path)
    assert d.lookup("Microsoft Hyper-V").targets == ("Hyper-V",)
    assert d.skills["Hyper-V"].parent == "Virtualization"
    assert d.lookup("kubernetes / openshift").targets == ("Kubernetes", "OpenShift")
    assert d.lookup("IT recruitment").action == "drop"
    assert d.lookup("Later") is None
    assert {r["source"] for r in rows_of(dictionary_path)[len(ROWS):]} == {"review"}
    again = apply_review(review, dictionary_path)
    assert (again["added"], again["already"]) == (0, 5)


def rows_of(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_apply_keeps_the_line_endings_of_a_windows_checkout(tmp_path: Path) -> None:
    dictionary_path = dictionary_file(tmp_path)
    dictionary_path.write_bytes(dictionary_path.read_bytes().replace(b"\n", b"\r\n"))
    apply_review(review_file(tmp_path, [{"raw": "IT recruitment", "decision": "drop"}]), dictionary_path)
    text = dictionary_path.read_bytes()
    assert text.count(b"\r\n") == text.count(b"\n") == len(ROWS) + 2  # header, rows, the new row
    assert Dictionary.load(dictionary_path).lookup("IT recruitment").action == "drop"


def test_new_skill_under_another_name_adds_its_row_and_an_alias(tmp_path: Path) -> None:
    dictionary_path = dictionary_file(tmp_path)
    review = review_file(tmp_path, [{"raw": "Linux Server", "decision": "new", "canonical": "Linux",
                                     "type": "technology"}])
    apply_review(review, dictionary_path)
    d = Dictionary.load(dictionary_path)
    assert d.skills["Linux"].type == "technology"
    assert d.lookup("Linux Server").targets == ("Linux",)


@pytest.mark.parametrize("row, message", [
    ({"raw": "X", "decision": "maybe"}, "is not one of"),
    ({"raw": "X", "decision": "new", "canonical": "X", "type": "tool"}, "needs a type"),
    ({"raw": "X", "decision": "new", "canonical": "SAP", "type": "technology"}, "use alias"),
    ({"raw": "X", "decision": "alias", "canonical": ""}, "needs the canonical name"),
    ({"raw": "X", "decision": "alias", "canonical": "Nowhere"}, "no canonical row"),
    ({"raw": "X", "decision": "new", "canonical": "X", "type": "technology", "parent": "Nowhere"}, "no canonical row"),
    ({"raw": "A/B", "decision": "split", "canonical": "SAP"}, "two or more"),
])
def test_a_wrong_decision_writes_nothing(tmp_path: Path, row: dict[str, str], message: str) -> None:
    dictionary_path = dictionary_file(tmp_path)
    before = dictionary_path.read_bytes()
    with pytest.raises(ValueError, match=message):
        apply_review(review_file(tmp_path, [row]), dictionary_path)
    assert dictionary_path.read_bytes() == before


def test_one_spelling_decided_twice_is_an_error(tmp_path: Path) -> None:
    review = review_file(tmp_path, [{"raw": "X", "decision": "drop"}, {"raw": "x", "decision": "alias",
                                                                       "canonical": "SAP"}])
    with pytest.raises(ValueError, match="already decided earlier"):
        apply_review(review, dictionary_file(tmp_path))


def test_review_file_round_trip_opens_in_excel(tmp_path: Path) -> None:
    path = tmp_path / "r.csv"
    write_review(suggest([posting("Hyper-V")], D), path)
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")  # BOM: Excel reads it as UTF-8
    assert read_review(path)[0]["raw"] == "Hyper-V"
    path.write_bytes("raw,decision\nHyper-V,new\n".encode())
    with pytest.raises(ValueError, match="missing columns"):
        read_review(path)
    path.write_bytes("raw,decision,canonical,type,parent\nKošice á,new,,,\n".encode("cp1250"))  # "á," is not UTF-8
    with pytest.raises(ValueError, match="CSV UTF-8"):
        read_review(path)

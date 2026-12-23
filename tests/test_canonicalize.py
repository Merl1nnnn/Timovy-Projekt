"""Tests for skills/canonicalize.py and its use in the export."""

import json
from pathlib import Path

import pytest

from scripts.export_results import export
from skills.canonicalize import apply, canonical_skills, unknown_report
from skills.dictionary import COLUMNS, Dictionary


def dictionary(*lines: str) -> Dictionary:
    d = Dictionary([dict(zip(COLUMNS, line.split("|"))) for line in lines])
    assert not d.errors, d.errors
    return d


D = dictionary(
    "PowerShell|PowerShell|map|technology||||",  # "Powershell" matches it folded, no alias row needed
    "JavaScript|JavaScript|map|technology||||", "TypeScript|TypeScript|map|technology||||",
    "JavaScript/TypeScript|JavaScript;TypeScript|split||||x|",
    "SAP|SAP|map|technology||||", "SAP S/4HANA|SAP S/4HANA|map|technology|SAP|||",
    "IEC|IEC|map|generic||||", "IEC 62443|IEC 62443|map|method||||",
    "English|English|map|human_language||||", "IT|IT|map|generic||||", "Doprava||drop||||x|not a skill",
    "Kubernetes|Kubernetes|map|technology||||",
)


def raw(name: str, skill: str | None = None, listed: str = "required", status: str = "kept",
        source: str = "llm", quote: str | None = "q") -> dict:
    return {"raw": name, "source": source, "llm_list": listed, "skill": skill or name, "status": status,
            "list": listed if status == "kept" else None, "quote": quote}


def test_known_split_dropped_and_unknown() -> None:
    record = {"skills_raw": [raw("Powershell"), raw("JavaScript/TypeScript", quote="JS/TS"), raw("Doprava"),
                             raw("Brand New Tool"), raw("Rust", status="unsupported")]}
    got = [(s["raw"], s["canonical"], s["type"], s["status"]) for s in canonical_skills(record, D)]
    assert got == [("Powershell", "PowerShell", "technology", "known"),
                   ("JavaScript/TypeScript", "JavaScript", "technology", "known"),
                   ("JavaScript/TypeScript", "TypeScript", "technology", "known"),
                   ("Doprava", None, None, "dropped"),
                   ("Brand New Tool", "Brand New Tool", None, "unknown")]  # only kept skills; Rust is not


def test_raw_spelling_wins_over_the_parser_cut() -> None:
    # normalize_skill turned "IEC 62443" into "IEC"; the raw name still knows the standard.
    s = canonical_skills({"skills_raw": [raw("IEC 62443", skill="IEC")]}, D)[0]
    assert (s["canonical"], s["type"]) == ("IEC 62443", "method")


@pytest.mark.parametrize("name", ["SAP S/4HANA (pokročilý)", "Kubernetes – a plus", "Kubernetes 1.29"])
def test_levels_versions_and_markers_are_ignored(name: str) -> None:
    assert canonical_skills({"skills_raw": [raw(name, skill="x")]}, D)[0]["status"] == "known"


def test_apply_builds_canonical_lists_quotes_and_keeps_parents() -> None:
    record = {"title": "Dev", "required_skills": ["old"], "nice_to_have_skills": [],
              "skills_raw": [raw("Powershell", quote="PowerShell scripts"), raw("PowerShell", listed="nice"),
                             raw("SAP S/4HANA", listed="nice", quote="S/4HANA a plus"), raw("Doprava"),
                             raw("English", source="rule", quote="English B2")]}
    out = apply(record, D)
    assert out["required_skills"] == ["PowerShell", "English"]  # the duplicate in nice goes to required
    assert out["nice_to_have_skills"] == ["SAP S/4HANA"]
    assert out["skill_evidence"] == {"PowerShell": "PowerShell scripts", "English": "English B2",
                                     "SAP S/4HANA": "S/4HANA a plus"}
    assert next(s for s in out["skills"] if s["canonical"] == "SAP S/4HANA")["parent"] == "SAP"
    assert out["title"] == "Dev" and record["required_skills"] == ["old"]  # a copy; the input is unchanged


def test_records_parsed_before_raw_names_fall_back_to_their_lists() -> None:
    record = {"required_skills": ["Powershell"], "nice_to_have_skills": ["IT"],
              "skill_evidence": {"Powershell": "Powershell 7"}}
    out = apply(record, D)
    assert out["required_skills"] == ["PowerShell"] and out["nice_to_have_skills"] == ["IT"]
    assert out["skill_evidence"] == {"PowerShell": "Powershell 7"}


def test_unknown_report_counts_postings() -> None:
    records = [{"skills_raw": [raw("Brand New Tool", quote="uses Brand New Tool"), raw("Brand New Tool")]},
               {"skills_raw": [raw("Brand New Tool"), raw("Odd Thing")]}, {"skills_raw": [raw("Powershell")]}]
    assert unknown_report(records, D) == [{"raw": "Brand New Tool", "postings": 2, "quote": "uses Brand New Tool"},
                                          {"raw": "Odd Thing", "postings": 1, "quote": "q"}]


def test_export_canonicalizes_real_postings_only(tmp_path: Path) -> None:
    record = {"title": "Dev", "source_url": "http://x/1", "required_skills": ["Powershell"],
              "nice_to_have_skills": [], "skill_evidence": {"Powershell": "Powershell, mail hr@example.com"},
              "skills_raw": [raw("Powershell", quote="Powershell, mail hr@example.com")]}
    source = tmp_path / "in.jsonl"
    source.write_text(json.dumps(record), encoding="utf-8")
    real = export(source, tmp_path / "real.json", "real")["jobs"][0]
    assert real["required_skills"] == ["PowerShell"]
    assert real["skill_evidence"] == {"PowerShell": "Powershell, mail [email removed]"}
    assert real["skills"] == [{"raw": "Powershell", "canonical": "PowerShell", "type": "technology", "parent": None,
                               "esco_uri": None, "list": "required", "status": "known",
                               "quote": "Powershell, mail [email removed]"}]
    assert "skills_raw" not in real
    synthetic = export(source, tmp_path / "synthetic.json", "synthetic")["jobs"][0]
    assert synthetic["required_skills"] == ["Powershell"] and "skills" not in synthetic

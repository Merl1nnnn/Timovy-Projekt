"""Offline checks for the team export, validation and ESCO integration."""
import json
from copy import deepcopy

import httpx
import pytest

from app.analyst_validation import validate_export
from occupations.catalog import VERSION, extract_page
from occupations.ranking import annotate
from parser.llm import OllamaClient
from scripts.import_analytics import read_sample
from storage.snapshots import history, load, save
from tests.test_parser import FakeClient

AT = "2026-11-15T10:00:00Z"
JOB = {"site": "test", "id": "1", "title": "Developer", "low_confidence": False, "confidence": 0.87,
       "required_skills": ["Python"], "skill_evidence": {"Python": "Python needed"}, "parsed_at": AT}
ROLE = {"uri": "http://data.europa.eu/esco/occupation/abc", "labels": {"en": "mobile application developer"},
        "code": "2514.2.2", "aliases": [], "essential": ["skill-a"], "optional": ["skill-b"]}
CATALOGUE = {"esco_version": VERSION, "occupations": [ROLE]}


def test_jsonl_uses_exporter_and_keeps_source_intact(tmp_path):
    source = tmp_path / "jobs.jsonl"
    original = json.dumps(JOB | {"private_text": "private", "salary_min": 2000, "salary_max": 1000})
    source.write_text(original)
    snapshot = read_sample(source)
    db = tmp_path / "snapshots.sqlite3"
    sid = save(snapshot, db)
    assert save(read_sample(source), db) == sid
    assert len(history(db)) == 1
    job = load(db)["jobs"][0]
    assert job["skills"][0]["type"] == "technology"
    assert job["confidence"] == JOB["confidence"] and job["low_confidence"] is False
    assert "reversed_salary" in job["analyst_validation"]["issues"]
    assert "private_text" not in job and source.read_text() == original


def test_published_json_retains_skill_metadata_and_parser_decisions(tmp_path):
    source = tmp_path / "jobs_real.json"
    job = JOB | {"skills": [{"type": "human_language", "canonical": "French", "esco_uri": "skill-a"}],
                 "low_confidence": True}
    original = json.dumps({"dataset_kind": "real", "generated_at": AT, "jobs": [job]})
    source.write_text(original)
    imported = read_sample(source)["jobs"][0]
    assert imported == job | {"analyst_validation": validate_export(job)}
    assert source.read_text() == original
    job["raw_text"] = "private"
    source.write_text(json.dumps({"dataset_kind": "real", "generated_at": AT, "jobs": [job]}))
    with pytest.raises(ValueError, match="Unexpected job fields"):
        read_sample(source)


def test_second_pass_is_optional_and_separate():
    original = deepcopy(JOB)
    client = FakeClient(['{"items":[]}'])
    report = validate_export(JOB, source_text="Python needed", evidence_client=client)
    assert report["status"] == "review"
    assert report["evidence"]["review_required"]
    assert JOB == original


def test_ranking_only_uses_known_dictionary_links():
    skills = [{"canonical": "A", "status": "known", "esco_uri": "skill-a"},
              {"canonical": "B", "status": "unknown", "esco_uri": "skill-b"}]
    job = {"title": "Unspecified", "skills": deepcopy(skills)}
    annotate([job], CATALOGUE)
    assert job["occupation_candidates"] == [] and job["skills"] == skills
    job["skills"][1]["status"] = "known"
    annotate([job], CATALOGUE)
    assert job["occupation_candidates"][0]["matched_names"] == ["A", "B"]


def test_occupation_version_and_corroborating_duties():
    assert VERSION == "v1.2.1"
    with pytest.raises(ValueError, match="Expected ESCO"):
        annotate([], CATALOGUE | {"esco_version": "v1.2.0"})
    jobs = [{"title": "iOS developer"}, {"title": "iOS developer", "summary": "Build native iOS apps"}]
    annotate(jobs, CATALOGUE)
    assert not jobs[0]["occupation_candidates"]
    assert jobs[1]["occupation_candidates"][0]["role_hint"]["summary"] == "ios apps"


def test_catalogue_keeps_it_occupations_only():
    def node(uri, code):
        return {"uri": uri, "code": code, "className": "Occupation", "preferredLabel": {"en": "Role"},
                "_links": {"hasEssentialSkill": [{"uri": "skill-a"}]}}

    nodes = [node(ROLE["uri"], ROLE["code"]), node("https://example.org/occupation/other", "1111.1"),
             node("https://example.org/isco/2512", "2512")]
    rows = extract_page({"concepts": nodes, "_embedded": {item["uri"]: item for item in nodes}})
    assert len(rows) == 1 and rows[0]["essential"] == ["skill-a"]


@pytest.mark.parametrize("options", [{}, {"think": False}, {"think": True}])
def test_ollama_thinking_opt_in(monkeypatch, options):
    client = OllamaClient("http://localhost", "fake", **options)
    sent = {}

    def reply(url, json):
        sent.update(json)
        return httpx.Response(200, json={"message": {"content": "{}"}})

    with client.http:
        monkeypatch.setattr(client.http, "post", reply)
        client.complete("test", [], {})
    assert {key: sent[key] for key in sent if key == "think"} == options

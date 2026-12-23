"""Synthetic regression cases independent of the local occupation download."""
from copy import deepcopy

import pytest

from occupations.catalog import VERSION, digest
from occupations.ranking import annotate
from occupations.role_hints import role_hints
from scripts.evaluate_occupations import compare


def role(code, name):
    return {"code": code, "uri": f"http://data.europa.eu/esco/occupation/{code}",
            "labels": {"en": name}, "aliases": [], "essential": [], "optional": []}


ROLES = [role("2511.3", "data analyst"), role("2519.1", "data quality specialist"),
         role("2511.4", "data scientist"), role("2511.20", "data engineer"),
         role("2512.4", "software developer"), role("2519.7", "software tester"),
         role("2512.7", "cloud DevOps engineer"), role("3512.1", "ICT help desk agent"),
         role("2513.5", "web developer"), role("2511.14", "ICT system architect"),
         role("2514.2.2", "mobile application developer"), role("2511.11", "artificial intelligence engineer"),
         role("2512.1", "cloud engineer"), role("2511.9", "ICT business analyst"),
         role("2511.10", "ICT consultant"), role("2522.1", "ICT system administrator")]
CAT = {"esco_version": VERSION, "occupations": ROLES}


@pytest.mark.parametrize("title,summary,expected", [
    ("Dátová analytička", "Pripravuje vizualizácie pre finančný tím.", "2511.3"),
    ("Platform Engineer", "Build continuous integration for distributed teams.", "2512.7"),
    ("Data Analyst", "Resolve data quality issues and report their causes.", "2519.1"),
    ("Data Scientist", "Build models and prepare reports for managers.", "2511.4"),
    ("Data Engineer", "Create ETL pipelines for dashboards.", "2511.20"),
    ("Front-end developer", "Build web applications for local authorities.", "2513.5"),
    ("⚙ Vývojár webu", "Vývoj webových aplikácií v malom tíme.", "2513.5"),
    ("Cloud engineer", "Scale Kubernetes clusters.", "2512.1"),
    ("Machine learning engineer", "Train neural networks for weather forecasts.", "2511.11"),
    ("QA Tester", "Príprava testovacích scenárov a testovanie aplikácií.", "2519.7"),
    ("Java Developer", "Design and implement new features.", "2512.4"),
    ("SAP konzultant", "Konfigurácia systému pre účtovníkov.", "2511.10"),
    ("iOS Developer", "Build iOS apps for sports clubs.", "2514.2.2"),
])
def test_role_supported_by_duties(title, summary, expected):
    job = {"title": title, "summary": summary}
    annotate([job], CAT)
    first = job["occupation_candidates"][0]
    assert first["code"] == expected
    assert first["role_hint"]["title"] in title
    assert first["role_hint"]["summary"] in summary


@pytest.mark.parametrize("title,summary", [
    ("Customer Support Agent", "Handle user requests about airline bookings."),
    ("HR Business Analyst", "Gather business requirements for hiring staff."),
    ("Finance consultant", "Implement business processes for the insurance sector."),
    ("Building architect", "Design architecture and review floor plans."),
    ("QA Engineer", "Manual tests for food quality."),
    ("Developer Academy", "Participants learn software development and programming."),
    ("Tester / Analyst / Developer", "Choose analysis or testing of software."),
    ("Mobile sales agent", "Sell Android applications to retailers."),
    ("GenAI engineer", "No AI models are involved."),
    ("Accountant", "Collaborate with engineers building data pipelines and dashboards."),
])
def test_do_not_guess_from_generic_titles_or_unrelated_tasks(title, summary):
    job = {"title": title, "summary": summary}
    annotate([job], CAT)
    assert not job["occupation_candidates"]


def test_context_uses_known_domain_without_creating_skill_links():
    job = {"title": "Consultant", "summary": "Configuration and implementation for clients.",
           "skills": [{"type": "domain", "canonical": "ERP", "status": "unknown"}]}
    assert not role_hints(job)
    job["skills"][0]["status"] = "known"
    annotate([job], CAT)
    assert job["occupation_candidates"][0]["code"] == "2511.10"
    assert job["occupation_candidates"][0]["matched_skills"] == []
    assert "esco_uri" not in job["skills"][0]


def test_catalogue_subset_and_stable_ranking():
    job = {"title": "Data Analyst", "summary": "Track data quality issues."}
    small = dict(CAT, occupations=ROLES[:1])
    annotate([job], small)
    assert job["occupation_candidates"][0]["score"] == 0.65
    annotate([job], CAT)
    assert [r["code"] for r in job["occupation_candidates"]] == ["2519.1", "2511.3"]
    expected = deepcopy(job["occupation_candidates"])
    annotate([job], dict(CAT, occupations=ROLES[::-1]))
    assert job["occupation_candidates"] == expected


def test_evaluate_frozen_baseline_without_leaking_labels_or_mutating_inputs():
    key = dict(site="mock", id="45", title="Data analyst")
    job = dict(key, summary="Resolve data quality issues.", occupation_candidates=[dict(ROLES[0], score=0.65)])
    snapshot = dict(snapshot_id="abc", jobs=[job], esco={"fingerprint": digest(CAT)})
    review = dict(key, primary=ROLES[1], alternatives=[], confidence="H")
    ref = dict(snapshot_id="abc", esco=VERSION, records=[review])
    original = deepcopy(snapshot)
    _, rows = compare(snapshot, ref, CAT)
    assert rows[0]["before"] == "different" and rows[0]["after"] == "exact"
    assert snapshot == original
    review["primary"] = ROLES[0]
    assert compare(snapshot, ref, CAT)[1][0]["after_first"] == "2519.1"
    with pytest.raises(ValueError, match="repeated"):
        compare(snapshot, dict(ref, records=[review, review]), CAT)
    with pytest.raises(ValueError, match="catalogue"):
        compare(snapshot, ref, dict(CAT, occupations=ROLES[:1]))


def test_web_evidence_beats_generic_development_regardless_of_uri_order():
    job = {"title": "Full-stack Developer", "summary": "Develop web applications using React."}
    catalogue = deepcopy(CAT)
    next(r for r in catalogue["occupations"] if r["code"] == "2512.4")["uri"] = "urn:/occupation/0000"
    annotate([job], catalogue)
    web, general = job["occupation_candidates"]
    assert (web["code"], general["code"]) == ("2513.5", "2512.4")
    assert web["score"] - general["score"] > 0.045


def test_devops_tool_in_testing_job_is_not_the_role():
    job = {"title": "Test Automation Engineer", "summary": "Maintain test cases in CI/CD."}
    annotate([job], CAT)
    assert [r["code"] for r in job["occupation_candidates"]] == ["2519.7"]

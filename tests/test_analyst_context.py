import json
from copy import deepcopy

import pytest

from app.analyst_context import SKILL_ENTITY_SCHEMA, followup_request, valid_context
from app.analyst_query import EMPTY, QUERY_SCHEMA, extract_query, mention


def demand_context(**filters):
    return {"intent": "skill_demand", "scope": "dataset", "target_skills": ["Python"],
            "filters": {"role": None, "seniority": None, "city": None,
                        "min_salary_eur_monthly": None, "skill_groups": []} | filters}


def no_model(*args):
    pytest.fail("This follow-up should not call the language model")


def test_full_conversation_preserves_context_and_uses_only_new_skill_for_model(monkeypatch):
    calls = []

    def fake(question, prompt, schema):
        calls.append(question)
        if schema == QUERY_SCHEMA:
            assert question == "Aký je dopyt po Pythone na Slovensku?"
            return json.dumps(EMPTY | {"intent": "skill_demand", "target_skill": mention("Python", "Pythone")})
        assert schema == SKILL_ENTITY_SCHEMA
        assert question == "Javou"
        return json.dumps(mention("Java", "Javou"))

    monkeypatch.setattr("app.analyst_query.complete_question", fake)
    first = extract_query("Aký je dopyt po Pythone na Slovensku?")
    second = extract_query("A iba v Bratislave?", first)
    third = extract_query("Porovnaj to s Javou.", second)
    fourth = extract_query("A čo junior pozície?", third)
    assert first == demand_context()
    assert second == demand_context(city="Bratislava")
    assert third["intent"] == "skill_comparison"
    assert third["target_skills"] == ["Python", "Java"]
    assert third["filters"] == second["filters"]
    assert fourth["target_skills"] == third["target_skills"]
    assert fourth["filters"] == third["filters"] | {"seniority": "junior"}
    assert calls == ["Aký je dopyt po Pythone na Slovensku?", "Javou"]


@pytest.mark.parametrize("question, field, value", [
    ("A iba v Košiciach?", "city", "Košice"), ("A čo vo Zvolene?", "city", "Zvolen"),
    ("Iba v Banskej Bystrici?", "city", "Banská Bystrica"), ("A v KE?", "city", "Košice"),
    ("Len senior pozície?", "seniority", "senior"), ("A pre mediorov?", "seniority", "medior"),
    ("A čo bez obmedzenia mesta?", "city", None), ("A všetky úrovne?", "seniority", None),
    ("A od 2 500 EUR mesačne?", "min_salary_eur_monthly", 2500),
    ("A bez mzdového filtra?", "min_salary_eur_monthly", None),
])
def test_refinements_change_one_field_without_model(monkeypatch, question, field, value):
    monkeypatch.setattr("app.analyst_query.complete_question", no_model)
    previous = demand_context(city="Bratislava", seniority="junior", min_salary_eur_monthly=1500,
                              role="Backend", skill_groups=[{"include": ["Docker"], "exclude": []}])
    previous["scope"] = "dashboard"
    snapshot = deepcopy(previous)
    result = extract_query(question, previous)
    assert result == previous | {"filters": previous["filters"] | {field: value}}
    assert previous == snapshot


def test_country_scope_and_comparison_context(monkeypatch):
    monkeypatch.setattr("app.analyst_query.complete_question", no_model)
    previous = {"intent": "profile_comparison", "scope": "dashboard", "target_skills": [],
                "target_roles": ["Backend", "DevOps"], "filters": demand_context(city="Bratislava")["filters"]}
    nationwide = extract_query("A na celom Slovensku?", previous)
    assert nationwide["scope"] == "dataset"
    assert nationwide["filters"]["city"] is None
    assert nationwide["target_roles"] == previous["target_roles"]
    assert extract_query("A čo junior pozície?", nationwide)["filters"]["seniority"] == "junior"


@pytest.mark.parametrize("question", [
    "A iba v Bratislave?", "A čo junior pozície?", "Porovnaj to s Javou.", "A čo Java?",
])
def test_followup_without_previous_query_is_refused(monkeypatch, question):
    monkeypatch.setattr("app.analyst_query.complete_question", no_model)
    assert extract_query(question) is None


@pytest.mark.parametrize("question", [
    "A iba v Bratislave a Košiciach?", "A iba junior alebo senior?",
    "A čo Java?", "A od 2000 USD mesačne?", "Porovnaj to s Javou a Rustom.",
])
def test_ambiguous_or_unsupported_followup_is_not_guessed(monkeypatch, question):
    monkeypatch.setattr("app.analyst_query.complete_question", no_model)
    assert extract_query(question, demand_context()) is None


@pytest.mark.parametrize("reply", [
    mention("Rust", "Javou"), mention("Java", "Jave"), mention("Python", "Javou"), {"name": None, "mention": None},
])
def test_new_skill_must_match_actual_mention(monkeypatch, reply):
    monkeypatch.setattr("app.analyst_query.complete_question", lambda *args: json.dumps(reply))
    assert extract_query("Porovnaj to s Javou.", demand_context()) is None


def test_followup_cannot_compare_duplicate_target(monkeypatch):
    monkeypatch.setattr("app.analyst_query.complete_question", lambda *args: json.dumps(mention("Python", "Pythonom")))
    assert extract_query("Porovnaj to s Pythonom.", demand_context()) is None


def test_standalone_question_starts_fresh_even_with_previous_query(monkeypatch):
    monkeypatch.setattr("app.analyst_query.complete_question", lambda *args: json.dumps(EMPTY | {
        "intent": "top_skills", "ranking": {"limit": 10, "skill_type": "technology"}}))
    old = demand_context(city="Bratislava", seniority="senior")
    query = extract_query("Ktorých 10 technológií je najžiadanejších?", old)
    assert query["intent"] == "top_skills"
    assert query["filters"]["city"] is None
    assert query["filters"]["seniority"] is None
    assert query["target_skills"] == []


@pytest.mark.parametrize("update", [
    {"scope": "global"}, {"intent": "forecasting"}, {"target_skills": ["Python", "Python"]},
    {"filters": {}}, {"filters": demand_context()["filters"] | {"min_salary_eur_monthly": True}},
    {"filters": demand_context()["filters"] | {"skill_groups": [{"include": ["Python"], "exclude": []}]}},
    {"filters": demand_context()["filters"] | {"skill_groups": [{"include": [], "exclude": []}]}},
    {"ranking": {"limit": 10, "skill_type": "all"}}, {"target_roles": ["Backend", "DevOps"]},
])
def test_malformed_previous_context_is_rejected(monkeypatch, update):
    monkeypatch.setattr("app.analyst_query.complete_question", no_model)
    previous = demand_context() | update
    assert not valid_context(previous)
    assert extract_query("A iba v Bratislave?", previous) is None


def test_context_parser_does_not_capture_standalone_questions():
    assert followup_request("Aký je dopyt po Pythone?") is None
    assert followup_request("Porovnaj Backend a DevOps pozície.") is None

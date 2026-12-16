import json

import pytest

from app.analyst_query import EMPTY, QUERY_SCHEMA, extract_query, mention, parse_query


def demand(name, text, **filters):
    return EMPTY | {"intent": "skill_demand", "target_skill": mention(name, text)} | filters


@pytest.mark.parametrize(("question", "reply", "scope", "target", "city", "level"), [
    ("Aký je dopyt po Ruste na Slovensku?", demand("Ruste", "Ruste"), "dataset", "Rust", None, None),
    ("Aký je dopyt po Jave v Košiciach?", demand("Java", "Jave", city="Košice"), "dataset", "Java", "Košice", None),
    ("Aký je dopyt po Pythone medzi juniormi?", demand("Python", "Pythone", seniority="junior"),
     "dataset", "Python", None, "junior"),
    ("Aký je dopyt po k8s v tomto výbere?", demand("k8s", "k8s"), "dashboard", "Kubernetes", None, None),
    ("Aký je dopyt po NovelTech?", demand("NovelTech", "NovelTech"), "dataset", "NovelTech", None, None),
])
def test_demand_keeps_target_separate_from_context(question, reply, scope, target, city, level):
    query = parse_query(json.dumps(reply), question)
    assert query["scope"] == scope
    assert query["target_skills"] == [target]
    assert query["filters"]["city"] == city
    assert query["filters"]["seniority"] == level
    assert query["filters"]["skill_groups"] == []


def test_context_skill_is_not_the_target():
    reply = demand("Python", "Pythone", skills=[mention("Docker", "Dockerom")])
    query = parse_query(json.dumps(reply), "Aký je dopyt po Pythone v ponukách s Dockerom?")
    assert query["filters"]["skill_groups"] == [{"include": ["Docker"], "exclude": []}]
    assert query["target_skills"] == ["Python"]


@pytest.mark.parametrize(("question", "reply"), [
    ("Aký je dopyt po Pythone?", demand("Docker", "Dockerom")),
    ("Aký je dopyt po Pythone?", demand("Python", "Pythone", skills=[mention("Python", "Pythone")])),
    ("Aký je dopyt po Pythone a Jave?", demand("Python", "Pythone")),
    ("Aký bude dopyt po Pythone?", demand("Python", "Pythone")),
    ("Aký je dopyt po Pythone?", EMPTY | {"skills": [mention("Python", "Pythone")]}),
])
def test_demand_refuses_unresolved_or_future_intents(question, reply):
    assert parse_query(json.dumps(reply), question) is None


def test_existing_job_search_is_routed_with_grouped_filters():
    query = parse_query(json.dumps(EMPTY | {"skills": [mention("Python", "Pythonom"), mention("Docker", "Dockeru")]}),
                        "Ukáž ponuky s Pythonom, ale bez Dockeru.")
    assert query["intent"] == "job_search"
    assert query["scope"] == "dashboard"
    assert query["filters"]["skill_groups"] == [{"include": ["Python"], "exclude": ["Docker"]}]
    nationwide = parse_query(json.dumps(EMPTY | {"skills": [mention("Python", "Pythonom")]}),
                             "Ukáž ponuky s Pythonom na Slovensku.")
    assert nationwide["scope"] == "dataset"


def test_model_integration_uses_structured_query_without_ollama(monkeypatch):
    def fake(question, prompt, schema):
        assert schema == QUERY_SCHEMA
        assert question == "Aký je dopyt po Ruste?"
        return json.dumps(demand("Rust", "Ruste"))
    monkeypatch.setattr("app.analyst_query.complete_question", fake)
    assert extract_query("Aký je dopyt po Ruste?")["target_skills"] == ["Rust"]


@pytest.mark.parametrize(("question", "kind", "limit", "context"), [
    ("Ktorých 10 technológií je najžiadanejších?", "technology", 10, {}),
    ("Top 5 zručností medzi juniormi v Bratislave", "all", 5, {"city": "Bratislava", "seniority": "junior"}),
    ("Najčastejšie cudzie jazyky v tomto výbere", "human_language", 10, {}),
    ("Top 3 mäkké zručnosti", "soft_skill", 3, {}),
])
def test_ranking_validates_explicit_parameters(question, kind, limit, context):
    reply = EMPTY | context | {"intent": "top_skills", "ranking": {"skill_type": kind, "limit": limit}}
    query = parse_query(json.dumps(reply), question)
    assert query["intent"] == "top_skills"
    assert query["ranking"] == {"skill_type": kind, "limit": limit}
    assert query["target_skills"] == []
    assert query["scope"] == ("dashboard" if "výbere" in question else "dataset")


@pytest.mark.parametrize(("question", "ranking"), [
    ("Top 5 technológií", {"limit": 10, "skill_type": "technology"}),
    ("Top 5 technológií", {"limit": 5, "skill_type": "human_language"}),
    ("Top 100 technológií", {"limit": 50, "skill_type": "technology"}),
    ("Top 5 programovacích jazykov", {"limit": 5, "skill_type": "human_language"}),
    ("Top 5 technológií podľa platu", {"limit": 5, "skill_type": "technology"}),
])
def test_ranking_does_not_change_the_requested_category_or_metric(question, ranking):
    reply = EMPTY | {"intent": "top_skills", "ranking": ranking}
    assert parse_query(json.dumps(reply), question) is None


@pytest.mark.parametrize(("question", "fields", "expected"), [
    ("Aký je medián mzdy Python developerov?", {"skills": [mention("Python", "Python")]}, {"skill_groups": [{"include": ["Python"], "exclude": []}]}),
    ("Aká je priemerná mzda juniorov v Bratislave?", {"seniority": "junior", "city": "Bratislava"}, {"seniority": "junior", "city": "Bratislava"}),
    ("Rozdelenie platov backendových pozícií", {"role": "Backend"}, {"role": "Backend"}),
    ("Aký je medián mzdy v EUR mesačne?", {}, {}),
    ("Aký je medián mzdy ponúk s Pythonom alebo Dockerom?", {"skills": [mention("Python", "Pythonom"), mention("Docker", "Dockerom")]},
     {"skill_groups": [{"include": ["Python"], "exclude": []}, {"include": ["Docker"], "exclude": []}]}),
    ("Aký je medián mzdy od 1500 EUR mesačne?", {"min_salary_eur_monthly": 1500}, {"min_salary_eur_monthly": 1500}),
])
def test_salary_analytics_routes_statistics_without_a_salary_floor(question, fields, expected):
    query = parse_query(json.dumps(EMPTY | fields | {"intent": "salary_analytics"}), question)
    assert query["intent"] == "salary_analytics"
    assert query["scope"] == "dataset"
    assert query["target_skills"] == []
    for field, value in expected.items():
        assert query["filters"][field] == value


@pytest.mark.parametrize("question", [
    "Aký je medián čistej mzdy?", "Aká je priemerná hodinová mzda?",
    "Aký je medián mzdy ročne?", "Aký je medián mzdy v USD?",
    "Koľko ponúk je od 1500 EUR mesačne?", "Top 5 technológií podľa priemernej mzdy?",
    "Aká je priemerná mzda podľa firiem?",
])
def test_salary_analytics_rejects_unsupported_statistics(question):
    assert parse_query(json.dumps(EMPTY | {"intent": "salary_analytics"}), question) is None


def comparison(*targets, **filters):
    return EMPTY | {"intent": "skill_comparison", "target_mentions": list(targets)} | filters


@pytest.mark.parametrize("question, connector", [
    ("Porovnaj dopyt po Pythone a Jave.", "a"),
    ("Porovnaj dopyt po Pythone vs. Jave.", "vs."),
])
def test_comparison_targets_are_independent_of_context(question, connector):
    query = parse_query(json.dumps(comparison(mention("Python", "Pythone"), mention("Java", "Jave"))), question)
    assert query["intent"] == "skill_comparison"
    assert query["target_skills"] == ["Python", "Java"]
    assert query["filters"]["skill_groups"] == []


def test_comparison_accepts_shared_context():
    query = parse_query(json.dumps(comparison(mention("Python", "Pythone"), mention("Java", "Jave"),
        skills=[mention("Docker", "Dockerom")], seniority="junior", city="Bratislava")),
        "Porovnaj dopyt po Pythone a Jave medzi juniormi s Dockerom v Bratislave.")
    assert query["filters"]["skill_groups"] == [{"include": ["Docker"], "exclude": []}]
    assert query["filters"]["seniority"] == "junior"
    assert query["filters"]["city"] == "Bratislava"


@pytest.mark.parametrize("question, targets", [
    ("Porovnaj dopyt po Pythone a Jave.", [mention("Python", "Pythone"), mention("Rust", "Rust")]),
    ("Porovnaj dopyt po k8s a Kubernetes.", [mention("k8s", "k8s"), mention("Kubernetes", "Kubernetes")]),
    ("Porovnaj dopyt po Pythone a Jave a Ruste.", [mention("Python", "Pythone"), mention("Java", "Jave")]),
    ("Porovnaj dopyt po Pythone bez Javy.", [mention("Python", "Pythone"), mention("Java", "Javy")]),
    ("Porovnaj mzdy Python a Java.", [mention("Python", "Python"), mention("Java", "Java")]),
    ("Porovnaj dopyt po Pythone v Bratislave a Jave v Košiciach.", [mention("Python", "Pythone"), mention("Java", "Jave")]),
])
def test_comparison_rejects_unresolved_or_noncomparable_targets(question, targets):
    assert parse_query(json.dumps(comparison(*targets)), question) is None


def relationships(*targets, kind="all", limit=10, **filters):
    return EMPTY | {"intent": "skill_relationships", "target_mentions": list(targets),
                    "ranking": {"limit": limit, "skill_type": kind}} | filters


@pytest.mark.parametrize("question, targets, kind, limit", [
    ("Ktoré technológie sa požadujú spolu s Dockerom?", [mention("Docker", "Dockerom")], "technology", 10),
    ("Aké zručnosti sa vyskytujú spolu s Pythonom, SQL a Dockerom?",
     [mention("Python", "Pythonom"), mention("SQL", "SQL"), mention("Docker", "Dockerom")], "all", 10),
    ("Top 5 technológií v kombinácii s Pythonom a Dockerom",
     [mention("Python", "Pythonom"), mention("Docker", "Dockerom")], "technology", 5),
])
def test_relationships_keep_all_anchors_out_of_context(question, targets, kind, limit):
    query = parse_query(json.dumps(relationships(*targets, kind=kind, limit=limit)), question)
    assert query["intent"] == "skill_relationships"
    assert query["target_skills"] == [target["name"] for target in targets]
    assert query["filters"]["skill_groups"] == []
    assert query["ranking"] == {"limit": limit, "skill_type": kind}


@pytest.mark.parametrize("question, targets", [
    ("Aké zručnosti sa vyskytujú spolu s Pythonom alebo Dockerom?", [mention("Python", "Pythonom"), mention("Docker", "Dockerom")]),
    ("Aké zručnosti sa vyskytujú spolu s Pythonom, SQL a Dockerom?", [mention("Python", "Pythonom")]),
    ("Aké zručnosti sa vyskytujú spolu s Pythonom, SQL a Dockerom?", [mention("SQL", "SQL"), mention("Docker", "Dockerom")]),
    ("Aké zručnosti sa vyskytujú spolu s k8s a Kubernetes?", [mention("k8s", "k8s"), mention("Kubernetes", "Kubernetes")]),
    ("Aké zručnosti sa vyskytujú spolu s Pythonom a SQL a Dockerom a Gitom?",
     [mention("Python", "Pythonom"), mention("SQL", "SQL"), mention("Docker", "Dockerom"), mention("Git", "Gitom")]),
])
def test_relationships_reject_ambiguous_or_excess_anchor_conditions(question, targets):
    assert parse_query(json.dumps(relationships(*targets)), question) is None


def test_existing_search_can_still_use_spolu_s():
    query = parse_query(json.dumps(EMPTY | {"skills": [mention("Python", "Python"), mention("Docker", "Dockerom")]}),
                        "Koľko ponúk spomína Python spolu s Dockerom?")
    assert query["intent"] == "job_search"
    assert query["filters"]["skill_groups"] == [{"include": ["Python", "Docker"], "exclude": []}]


def profile(*targets, **filters):
    return EMPTY | {"intent": "profile_comparison", "target_mentions": list(targets)} | filters


@pytest.mark.parametrize("question, targets, filters", [
    ("Porovnaj Backend a DevOps pozície.", [mention("Backend", "Backend"), mention("DevOps", "DevOps")], {}),
    ("Porovnaj Backend a Support pozície.", [mention("Backend", "Backend"), mention("Support", "Support")], {}),
    ("Porovnaj backendové a frontendové pozície medzi juniormi v Bratislave.",
     [mention("Backend", "backendové"), mention("Frontend", "frontendové")], {"seniority": "junior", "city": "Bratislava"}),
    ("Porovnaj SRE vs QA pozície s Pythonom.", [mention("DevOps", "SRE"), mention("QA", "QA")],
     {"skills": [mention("Python", "Pythonom")]}),
])
def test_profile_comparison_keeps_roles_out_of_shared_filters(question, targets, filters):
    query = parse_query(json.dumps(profile(*targets, **filters)), question)
    assert query["intent"] == "profile_comparison"
    assert query["target_roles"] == [item["name"] for item in targets]
    assert query["target_skills"] == []
    assert query["filters"]["role"] is None


@pytest.mark.parametrize("question, targets", [
    ("Porovnaj Backend a DevOps pozície.", [mention("Backend", "Backend"), mention("QA", "DevOps")]),
    ("Porovnaj DevOps a SRE pozície.", [mention("DevOps", "DevOps"), mention("DevOps", "SRE")]),
    ("Porovnaj Backend a DevOps a QA pozície.", [mention("Backend", "Backend"), mention("DevOps", "DevOps")]),
    ("Porovnaj Backend v Bratislave a DevOps v Košiciach.", [mention("Backend", "Backend"), mention("DevOps", "DevOps")]),
    ("Porovnaj Backend a Lawyer pozície.", [mention("Backend", "Backend"), mention("Lawyer", "Lawyer")]),
    ("Porovnaj dopyt po Pythone a Jave.", [mention("Backend", "Pythone"), mention("DevOps", "Jave")]),
])
def test_profile_comparison_rejects_ungrounded_or_distinct_contexts(question, targets):
    assert parse_query(json.dumps(profile(*targets)), question) is None

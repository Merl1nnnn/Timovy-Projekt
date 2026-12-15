import json

import pytest

from app.analytics_chat import extract_filters, parse_filters
from app.skill_expression import build_skill_groups


REPLY = {
    "supported": True,
    "role": "Backend",
    "seniority": None,
    "skills": [{"name": " C++ ", "mention": "C++"}, {"name": "Docker", "mention": "Dockerom"}],
    "city": " Košice ",
    "min_salary_eur_monthly": None,
}
QUESTION = "Ukáž mi backendové pozície s C++ alebo Dockerom v Košiciach."


def test_chat_reply_contains_only_validated_filters():
    expected = {
        "role": "Backend", "seniority": None, "city": "Košice", "min_salary_eur_monthly": None,
        "skill_groups": [{"include": ["C++"], "exclude": []}, {"include": ["Docker"], "exclude": []}],
    }
    assert parse_filters(json.dumps(REPLY), QUESTION) == expected
    assert parse_filters(json.dumps(REPLY | {"supported": False}), QUESTION) is None


@pytest.mark.parametrize("change", [
    {"count": 42}, {"role": "Unknown"}, {"skills": "Docker"}, {"skills": [""]},
    {"city": ["Košice"]}, {"supported": "true"}, {"skills": [{"name": "Docker"}]},
    {"seniority": "expert"}, {"seniority": ["junior", "senior"]},
    {"min_salary_eur_monthly": True}, {"min_salary_eur_monthly": "1500"}, {"min_salary_eur_monthly": -1500},
])
def test_chat_rejects_malformed_model_filters(change):
    with pytest.raises(ValueError):
        parse_filters(json.dumps(REPLY | change), QUESTION)


def test_chat_preserves_the_explicit_posting_level():
    question = QUESTION.replace("backendové", "juniorské backendové")
    response = REPLY | {"seniority": "junior"}
    assert parse_filters(json.dumps(response), question)["seniority"] == "junior"
    assert parse_filters(json.dumps(REPLY), question) is None
    assert parse_filters(json.dumps(REPLY | {"seniority": "senior"}), question) is None
    assert parse_filters(json.dumps(response), question.replace("juniorské", "juniorské a seniorské")) is None


@pytest.mark.parametrize(("pay_clause", "minimum"), [
    ("od 1 500 EUR na mesiac", 1500),
    ("aspoň 1.500,50 € mesačne", 1500.50),
    ("minimálne 1500 eur/mesiac", 1500),
    ("від 1500 євро на місяць", 1500),
])
def test_chat_verifies_the_salary_floor_without_changing_skill_groups(pay_clause, minimum):
    question = QUESTION.removesuffix(".") + f" a s platom {pay_clause}."
    filters = parse_filters(json.dumps(REPLY | {"min_salary_eur_monthly": minimum}), question)
    assert filters["min_salary_eur_monthly"] == minimum
    assert filters["skill_groups"] == [{"include": ["C++"], "exclude": []}, {"include": ["Docker"], "exclude": []}]
    assert parse_filters(json.dumps(REPLY), question) is None
    assert parse_filters(json.dumps(REPLY | {"min_salary_eur_monthly": minimum + 1}), question) is None


@pytest.mark.parametrize("pay_clause", [
    "do 1500 EUR mesačne",
    "od 1500 EUR ročne",
    "od 1500 USD mesačne",
    "od 1500 EUR mesačne v čistom",
    "od 1500 EUR mesačne do 1800",
    "od 1500 EUR mesačne alebo od 1600 EUR mesačne",
])
def test_unsupported_pay_conditions_cannot_be_dropped_or_reinterpreted(pay_clause):
    question = QUESTION.removesuffix(".") + f" {pay_clause}."
    assert parse_filters(json.dumps(REPLY), question) is None
    assert parse_filters(json.dumps(REPLY | {"min_salary_eur_monthly": 1500}), question) is None


def test_chat_does_not_invent_a_salary_floor():
    assert parse_filters(json.dumps(REPLY | {"min_salary_eur_monthly": 1500}), QUESTION) is None


@pytest.mark.parametrize("question", [
    "Ukáž ponuky s Pythonom, prípadne s Javou.",
    "Ukáž ponuky s Pythonom okrem Dockeru.",
])
def test_chat_rejects_unsupported_exclusions(question):
    assert extract_filters(question) is None


@pytest.mark.parametrize(("expression", "expected"), [
    ("(Python a SQL) alebo Docker", [["Python", "SQL"], ["Docker"]]),
    ("Python a SQL alebo Docker", [["Python", "SQL"], ["Docker"]]),
    ("Python alebo SQL a Docker", [["Python"], ["SQL", "Docker"]]),
    ("(Python alebo SQL) a Docker", [["Python", "Docker"], ["SQL", "Docker"]]),
    ("(Python і SQL) або Docker", [["Python", "SQL"], ["Docker"]]),
    ("Python, SQL a Docker", [["Python", "SQL", "Docker"]]),
])
def test_build_skill_groups_respects_parentheses_and_and_precedence(expression, expected):
    skills = [{"name": name, "mention": name} for name in ["Python", "SQL", "Docker"]]
    assert build_skill_groups(f"Koľko ponúk spomína {expression}?", skills) == [
        {"include": group, "exclude": []} for group in expected
    ]


@pytest.mark.parametrize("question", [
    "Koľko ponúk spomína (Python alebo Docker?",
    "Ukáž ponuky s Python alebo Docker v Bratislave alebo v Košiciach.",
    "Ukáž ponuky s Python a SQL alebo Docker.",
    "Ukáž ponuky s Python alebo Docker a SQL.",
])
def test_incomplete_or_out_of_scope_expressions_are_rejected(question):
    skills = [{"name": name, "mention": name} for name in ["Python", "Docker"]]
    assert build_skill_groups(question, skills) is None


def test_skill_mentions_cannot_consume_connectors():
    assert build_skill_groups(
        "Ukáž ponuky s Python alebo Docker.",
        [{"name": "Python", "mention": "Python alebo Docker"}],
    ) is None


@pytest.mark.parametrize(("expression", "names", "expected"), [
    ("Pythonom, ale bez Dockeru", ["Pythonom", "Dockeru"], [(["Python"], ["Docker"])]),
    ("Python bez Dockeru", ["Python", "Dockeru"], [(["Python"], ["Docker"])]),
    ("bez Dockeru", ["Dockeru"], [([], ["Docker"])]),
    ("(Python alebo SQL) ale bez Dockeru", ["Python", "SQL", "Dockeru"], [
        (["Python"], ["Docker"]), (["SQL"], ["Docker"]),
    ]),
    ("(Python bez Dockeru) alebo SQL", ["Python", "Dockeru", "SQL"], [
        (["Python"], ["Docker"]), (["SQL"], []),
    ]),
    ("bez Dockeru a bez Kubernetes", ["Dockeru", "Kubernetes"], [([], ["Docker", "Kubernetes"])]),
])
def test_bez_excludes_the_following_skill(expression, names, expected):
    canonical = {"Pythonom": "Python", "Dockeru": "Docker"}
    skills = [{"name": canonical.get(name, name), "mention": name} for name in names]
    assert build_skill_groups(f"Ukáž ponuky {expression}.", skills) == [
        {"include": include, "exclude": exclude} for include, exclude in expected
    ]


@pytest.mark.parametrize(("question", "mentions"), [
    ("Ukáž ponuky s Python, ale bez Dockeru.", ["Python"]),
    ("Ukáž ponuky s Python, ale bez Dockeru.", ["Dockeru"]),
    ("Koľko ponúk je bez Dockeru?", []),
    ("Ukáž ponuky bez Dockeru alebo Kubernetes.", ["Dockeru", "Kubernetes"]),
    ("Ukáž ponuky bez (Dockeru alebo Kubernetes).", ["Dockeru", "Kubernetes"]),
])
def test_bez_queries_with_missing_or_ambiguous_scope_do_not_return_partial_filters(question, mentions):
    skills = [{"name": mention, "mention": mention} for mention in mentions]
    assert build_skill_groups(question, skills) is None

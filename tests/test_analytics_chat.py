import json

import pytest

from app.analytics_chat import extract_filters, parse_filters
from app.skill_expression import build_skill_groups


REPLY = {
    "supported": True,
    "role": "Backend",
    "skills": [{"name": " C++ ", "mention": "C++"}, {"name": "Docker", "mention": "Dockerom"}],
    "city": " Košice ",
}
QUESTION = "Ukáž mi backendové pozície s C++ alebo Dockerom v Košiciach."


def test_chat_reply_contains_only_validated_filters():
    expected = {"role": "Backend", "skill_groups": [["C++"], ["Docker"]], "city": "Košice"}
    assert parse_filters(json.dumps(REPLY), QUESTION) == expected
    assert parse_filters(json.dumps(REPLY | {"supported": False}), QUESTION) is None


@pytest.mark.parametrize("change", [
    {"count": 42}, {"role": "Unknown"}, {"skills": "Docker"}, {"skills": [""]},
    {"city": ["Košice"]}, {"supported": "true"}, {"skills": [{"name": "Docker"}]},
])
def test_chat_rejects_malformed_model_filters(change):
    with pytest.raises(ValueError):
        parse_filters(json.dumps(REPLY | change), QUESTION)


@pytest.mark.parametrize("question", [
    "Koľko ponúk je bez Dockeru?",
    "Ukáž ponuky s Pythonom, prípadne s Javou.",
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
    assert build_skill_groups(f"Koľko ponúk spomína {expression}?", skills) == expected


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

import json

import pytest

from app.analytics_chat import extract_filters, parse_filters


REPLY = {"supported": True, "role": "Backend", "skills": [" C++ ", "Docker"], "city": " Košice ", "skill_match": "all"}


def test_chat_reply_contains_only_validated_filters():
    expected = {"role": "Backend", "skills": ["C++", "Docker"], "city": "Košice", "skill_match": "all"}
    assert parse_filters(json.dumps(REPLY)) == expected
    assert parse_filters(json.dumps(REPLY | {"skill_match": "any"})) == expected | {"skill_match": "any"}
    assert parse_filters(json.dumps(REPLY | {"supported": False})) is None


@pytest.mark.parametrize("change", [
    {"count": 42}, {"role": "Unknown"}, {"skills": "Docker"}, {"skills": [""]},
    {"city": ["Košice"]}, {"supported": "true"},
    {"skill_match": "or"}, {"skill_match": "any", "skills": ["Docker", " docker "]},
])
def test_chat_rejects_malformed_model_filters(change):
    with pytest.raises(ValueError):
        parse_filters(json.dumps(REPLY | change))


@pytest.mark.parametrize("question", [
    "Koľko ponúk je bez Dockeru?",
    "Ukáž ponuky s Pythonom, prípadne s Javou.",
    "Ukáž ponuky s Pythonom a SQL alebo Dockerom.",
])
def test_chat_rejects_exclusions_and_mixed_skill_groups(question):
    assert extract_filters(question) is None


def test_chat_rejects_and_filters_for_an_explicit_or_question(monkeypatch):
    class Client:
        def __init__(self, *args, **kwargs):
            self.http = self

        def complete(self, *args):
            return json.dumps(REPLY)

        def close(self):
            pass

    monkeypatch.setattr("parser.llm.OllamaClient", Client)
    assert extract_filters("Ukáž pozície s C++ alebo Dockerom.") is None

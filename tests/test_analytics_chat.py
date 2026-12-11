import json

import pytest

from app.analytics_chat import extract_filters, parse_filters


def test_chat_reply_contains_only_validated_filters():
    reply = {"supported": True, "role": "Backend", "skills": [" C++ ", "Docker"], "city": " Košice "}
    assert parse_filters(json.dumps(reply)) == {"role": "Backend", "skills": ["C++", "Docker"], "city": "Košice"}
    assert parse_filters(json.dumps({"supported": False, "role": None, "skills": [], "city": None})) is None


@pytest.mark.parametrize("change", [
    {"count": 42}, {"role": "Unknown"}, {"skills": "Docker"}, {"skills": [""]},
    {"city": ["Košice"]}, {"supported": "true"},
])
def test_chat_rejects_malformed_model_filters(change):
    reply = {"supported": True, "role": "Backend", "skills": ["Docker"], "city": "Košice"}
    with pytest.raises(ValueError):
        parse_filters(json.dumps(reply | change))


@pytest.mark.parametrize("question", [
    "Ukáž ponuky s Pythonom alebo Dockerom.",
    "Koľko ponúk je bez Dockeru?",
    "Ukáž ponuky s Pythonom, prípadne s Javou.",
])
def test_chat_does_not_turn_alternatives_or_exclusions_into_and_filters(question):
    assert extract_filters(question) is None

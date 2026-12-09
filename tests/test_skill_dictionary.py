"""Tests for skills/dictionary.csv and its loader."""

import pytest

from skills.dictionary import COLUMNS, TYPES, Dictionary, fold


@pytest.fixture(scope="module")
def real() -> Dictionary:
    return Dictionary.load()  # strict: any error in the CSV fails here


def rows(*lines: str) -> list[dict[str, str]]:
    return [dict(zip(COLUMNS, line.split("|"))) for line in lines]


@pytest.mark.parametrize("a,b", [("Power automate", "Power-Automate"), ("Next JS", "Next.js"),
                                 ("virtualizácia", "Virtualizacia"), ("TensorFlow", "Tensorflow")])
def test_fold_ignores_case_diacritics_and_punctuation(a: str, b: str) -> None:
    assert fold(a) == fold(b)


@pytest.mark.parametrize("a,b", [(".NET", "NET"), ("C#", "C"), ("C++", "C"), ("C#", "C++")])
def test_fold_keeps_what_changes_the_meaning(a: str, b: str) -> None:
    assert fold(a) != fold(b)


@pytest.mark.parametrize("raw,action,targets", [
    ("Powershell", "map", ("PowerShell",)), ("k8s", "map", ("Kubernetes",)), ("Elastic Search", "map", ("Elasticsearch",)),
    (".Net Core", "map", (".NET",)), ("Next JS", "map", ("Next.js",)), ("REST", "map", ("REST API",)),
    ("project management", "map", ("Project management",)), ("OWASP Top", "map", ("OWASP Top 10",)),
    ("JavaScript/TypeScript", "split", ("JavaScript", "TypeScript")), ("Doprava", "drop", ()),
])
def test_known_spellings(real: Dictionary, raw: str, action: str, targets: tuple[str, ...]) -> None:
    entry = real.lookup(raw)
    assert entry is not None and (entry.action, entry.targets) == (action, targets)


def test_every_skill_has_a_type_and_generic_names_are_marked(real: Dictionary) -> None:
    assert all(skill.type in TYPES for skill in real.skills.values())
    assert {real.skills[n].type for n in ("IT", "Data", "Microsoft")} == {"generic"}
    assert real.skills["English"].type == "human_language" and real.skills["Communication"].type == "soft_skill"


def test_parents_form_families(real: Dictionary) -> None:
    assert real.ancestors("SAP S/4HANA") == ["SAP"]
    assert real.ancestors("LLM") == ["Generative AI", "AI"]
    assert real.ancestors("Python") == []


def test_unknown_spelling_is_none(real: Dictionary) -> None:
    assert real.lookup("Some brand new framework") is None


@pytest.mark.parametrize("lines,message", [
    (["K8s|Kubernetes|map||||x|"], "no canonical row"),
    (["Kubernetes|Kubernetes|map|tool||||"], "needs a type"),
    (["Kubernetes|Kubernetes|map|technology||||", "k8s|Kubernetes|map|technology||||"], "is an alias"),
    (["Kubernetes|Kubernetes|map|technology||||", "KUBERNETES|Kubernetes|map||||x|"], "repeats"),
    (["A|A|map|technology|B|||", "B|B|map|technology|A|||"], "loops"),
    (["A|A|map|technology|Nope|||"], "parent 'Nope'"),
    (["A/B|A|split||||x|", "A|A|map|technology||||"], "two or more"),
    (["IT|IT|drop||||x|"], "must have no canonical"),
    (["A|A|map|technology||http://example.com/x||"], "not an ESCO"),
    (["A|A|merge|technology||||"], "action 'merge'"),
])
def test_validation_catches_mistakes(lines: list[str], message: str) -> None:
    errors = Dictionary(rows(*lines)).errors
    assert any(message in e for e in errors), errors


def test_valid_esco_uri_is_accepted() -> None:
    uri = "http://data.europa.eu/esco/skill/ccd0a1d9-afda-43d9-b901-96344886e14d"
    d = Dictionary(rows(f"Python|Python|map|technology||{uri}||"))
    assert not d.errors and d.skills["Python"].esco_uri == uri

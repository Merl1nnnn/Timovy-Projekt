import json
from pathlib import Path
from typing import Any

import pytest

from parser.extract import ExtractionError, extract
from parser.html_text import html_to_text, page_title
from parser.normalize import (detect_language, move_marked_to_nice, normalize, normalize_location, normalize_skill,
                              salary_from_text)
from parser.quality import check
from parser.rules import check_experience, find_evidence, languages_from_text, name_pattern, seniority_from_title
from parser.run import run
from parser.schema import JobExtraction, llm_json_schema

PAGE_TEXT = """Senior Java vývojár (m/ž)
TatraSoft s.r.o.
Miesto práce
Bratislava - Staré Mesto
Základná zložka mzdy (brutto)
3 000 – 4 200 EUR/mesiac
Požadujeme:
- min. 5 rokov praxe
- Java, spring boot, k8s
- English (B2+)
Výhodou je: Kafka
Možnosť home office 2 dni v týždni."""

GOOD: dict[str, Any] = {
    "title": "Senior Java vývojár (m/ž)", "company": "TatraSoft s.r.o.", "location": "Bratislava - Staré Mesto",
    "workplace_type": "hybrid", "employment_type": "full_time", "specialization": "Java",
    "required_skills": ["Java", "spring boot", "Kubernetes (k8s)", "English (B2+)"],
    "nice_to_have_skills": ["Kafka"], "min_experience_years": 5, "education": None,
    "salary_min": 3000, "salary_max": 4200, "salary_currency": "eur",
    "summary": "Backend  Java development\nfor TatraSoft.",
}


class FakeClient:
    """Returns predefined replies and records the requests."""

    name = "fake"

    def __init__(self, replies: list[str]) -> None:
        self.replies = list(replies)
        self.calls: list[list[dict[str, str]]] = []

    def complete(self, system: str, messages: list[dict[str, str]], schema: dict[str, Any]) -> str:
        self.calls.append(list(messages))
        return self.replies.pop(0)


# ------------------------------------------------------------------ extract + retry

def test_extract_valid_first_try() -> None:
    client = FakeClient([json.dumps(GOOD)])
    posting, attempts = extract(client, PAGE_TEXT, "http://x/1")
    assert attempts == 1
    assert posting.source_url == "http://x/1"
    assert posting.location == "Bratislava"
    assert posting.salary_currency == "EUR"
    assert posting.remote is True and posting.language == "sk"
    assert posting.required_skills == ["Java", "Spring Boot", "Kubernetes", "English"]
    assert posting.nice_to_have_skills == ["Kafka"]
    assert posting.min_experience_years == 5
    assert posting.summary == "Backend Java development for TatraSoft."


def test_extract_retries_on_invalid_json_and_feeds_error_back() -> None:
    bad_salary = GOOD | {"salary_min": 5000, "salary_max": 1000}
    client = FakeClient(["not json at all", json.dumps(bad_salary), json.dumps(GOOD)])
    posting, attempts = extract(client, PAGE_TEXT, "http://x/1")
    assert attempts == 3
    assert posting.salary_min == 3000
    last_call = client.calls[-1]
    assert last_call[-2]["role"] == "assistant"
    assert "salary_min must be <= salary_max" in last_call[-1]["content"]


def test_extract_gives_up_after_max_retries() -> None:
    client = FakeClient(['{"title": 1}'] * 3)
    with pytest.raises(ExtractionError) as err:
        extract(client, PAGE_TEXT, "http://x/1")
    assert err.value.attempts == 3


def test_schema_is_strict_for_structured_output() -> None:
    schema = llm_json_schema()
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])


# ------------------------------------------------------------------ normalize

@pytest.mark.parametrize("raw, canon", [
    ("js", "JavaScript"), ("JS", "JavaScript"), ("k8s", "Kubernetes"), ("postgres", "PostgreSQL"),
    ("React.js", "React"), ("HTML5", "HTML"), ("Kubernetes (k8s)", "Kubernetes"), ("Java 17+", "Java"),
    ("English (B2+)", "English"), ("angličtina min. B2", "English"), ("Agile/Scrum", "Scrum"),
    ("great communicator", "Communication"), ("dobré komunikačné schopnosti", "Communication"),
    ("práca v Scrum tíme", "Scrum"), ("fluent Slovak or Czech", "Slovak"),
    ("SomethingNew", "SomethingNew"), (".NET", ".NET"), ("TYPO3", "TYPO3"), ("C++", "C++"),
])
def test_normalize_skill(raw: str, canon: str) -> None:
    assert normalize_skill(raw) == canon


@pytest.mark.parametrize("raw, city", [
    ("BA", "Bratislava"), ("Kosice", "Košice"), ("Košice - Juh", "Košice"), ("Zilina", "Žilina"),
    ("Bratislava, Bratislavský kraj, Slovakia", "Bratislava"), ("Slovakia (Remote)", None),
    ("Práca z domu", None), (None, None), ("null", None), ("-", None),
])
def test_normalize_location(raw: str | None, city: str | None) -> None:
    assert normalize_location(raw) == city


def test_normalize_lists_consistency() -> None:
    ex = JobExtraction(**(GOOD | {"required_skills": ["js", "Communication skills", "JavaScript"],
                                  "nice_to_have_skills": ["javascript", "ts"]}))
    n = normalize(ex, "u", PAGE_TEXT + "\n- dobré komunikačné schopnosti\n- JavaScript, TypeScript")
    assert n.required_skills == ["JavaScript", "Communication", "English"]  # English comes from the page rule
    assert n.nice_to_have_skills == ["TypeScript"]  # duplicate of a required skill removed


def test_long_duty_sentences_are_not_skills() -> None:
    reply = GOOD | {"required_skills": ["Java", "analýza a vyhodnocovanie bezpečnostných incidentov v sieti"]}
    p, _ = extract(FakeClient([json.dumps(reply)]), PAGE_TEXT, "u")
    assert p.required_skills == ["Java", "English"]


def test_workplace_type_maps_to_remote_and_location() -> None:
    # fully remote without a city -> location null
    p, _ = extract(FakeClient([json.dumps(GOOD | {"workplace_type": "remote", "location": "Slovakia (Remote)"})]),
                   PAGE_TEXT, "u")
    assert p.remote is True and p.location is None
    # the model said remote but named a city -> keep the city (quality catches the remote error)
    p, _ = extract(FakeClient([json.dumps(GOOD | {"workplace_type": "remote", "location": "Košice, Slovakia"})]),
                   PAGE_TEXT, "u")
    assert p.remote is True and p.location == "Košice"
    p, _ = extract(FakeClient([json.dumps(GOOD | {"workplace_type": "on-site"})]), PAGE_TEXT, "u")
    assert p.remote is False and p.location == "Bratislava"


def test_detect_language_ignores_slovak_site_chrome() -> None:
    chrome = "Miesto práce\nDruh pracovného pomeru\nSvoj životopis posielajte cez tlačidlo na ponuku a len vybraných.\n"
    english = ("- build and maintain backend services\n- write tests and do code reviews\n"
               "We are looking for someone with 5+ years of experience. Your daily stack: Java and Kafka.")
    assert detect_language(chrome + english) == "en"
    assert detect_language(chrome + "Hľadáme posilu do tímu, ktorá má prax. Pracovať budeš s Java a Kafka.") == "sk"


def test_marked_bullets_move_to_nice_to_have() -> None:
    text = "Who we're looking for:\n- Azure\n- dbt – a plus\n- Airflow (bonus)\n- Kafka (výhodou)\n- SQL"
    req, nice = move_marked_to_nice(["Azure", "dbt", "Airflow", "Kafka", "SQL"], ["Python"], text)
    assert req == ["Azure", "SQL"]
    assert nice == ["Python", "dbt", "Airflow", "Kafka"]
    # free text is left alone: a single sentence there holds both required and nice-to-have skills
    req, nice = move_marked_to_nice(["Java"], [], "Pracovať budeš s Java. Výhodou je Kafka.")
    assert req == ["Java"]


def test_drops_invented_soft_skills_experience_and_markers() -> None:
    reply = GOOD | {"required_skills": ["Java", "English", "Slovak", "Scrum", "5+ years of hands-on experience"],
                    "nice_to_have_skills": ["Kafka – a plus", "2-4 roky praxe"],
                    "min_experience_years": 99}
    text = PAGE_TEXT + "\nTatraSoft je firma so sídlom na Slovensku, offices in Slovakia."
    p, _ = extract(FakeClient([json.dumps(reply)]), text, "u")
    assert p.required_skills == ["Java", "English"]  # Slovak/Scrum are not mentioned on the page
    assert p.nice_to_have_skills == ["Kafka"]
    assert p.min_experience_years is None  # an unrealistic value is dropped


# ------------------------------------------------------------------ rules

@pytest.mark.parametrize("title, level", [
    ("Senior Java vývojár (m/ž)", "senior"), ("Skúsený programátor", "senior"), ("Jr. QA Tester", "junior"),
    ("IP sieťový inžinier (Medior / Senior)", "medior"), ("Senior Team Lead", "lead"),
    ("Global IT Director", "lead"), ("AI Solutions Architect", None), ("Middleware Engineer", None),
    ("Leadership Trainer", None),
])
def test_seniority_comes_only_from_the_title(title: str, level: str | None) -> None:
    assert seniority_from_title(title) == level


@pytest.mark.parametrize("model, text, years", [
    (3, "Požadujeme Java", None),                              # invented
    (3, "min. 3 roky praxe", 3), (5, "5+ years of experience", 5), (2, "2 – 4 roky praxe", 2),
    (2, "at least two years", 2), (5, "minimálne päť rokov praxe", 5),
    (3, "13 rokov na trhu", None),                             # 3 is not 13
    (None, "Počet rokov praxe\n4", 4), (None, "Prax na pozícii/v oblasti\n5-10 years", 5),
    (None, "Prax na pozícii/v oblasti\nIT, ICT", None),
    (None, "Number of years of experience\n5\nExperience in the position/sector\n3", 5),
    (None, "Pozícia je vhodná pre\nAbsolventa", 0), (None, "The job is suitable for:\nGraduate", 0),
    (None, "We are not looking for fresh graduates.", None),
    (2, "Pozícia je vhodná pre\nAbsolventa\nmin. 2 roky praxe", 2),
    (0, "Požadujeme Java", None), (99, "99 rokov", None),
])
def test_experience_needs_proof_on_the_page(model: int | None, text: str, years: int | None) -> None:
    assert check_experience(model, text) == years


@pytest.mark.parametrize("text, expected", [
    ("Jazykové znalosti\nAnglický jazyk - Pokročilý (C1) a Slovenský jazyk - Expert (C2)",
     {"English": True, "Slovak": True}),
    ("Fluent English; German is a plus", {"English": True, "German": False}),
    ("Proficiency in English (B2-C1), German skills are a plus.", {"English": True, "German": False}),
    ("- nemčina výhodou", {"German": False}),
    ("Výhodou je:\n- znalosť nemčiny\nPonúkame", {"German": False}),
    ("English and Slovak language", {"English": True, "Slovak": True}),
    ("Please send your CV in English", {}), ("Životopis v slovenčine", {}),
    ("German language bonus up to 400€", {}), ("language courses for German & English", {}),
    ("Sídlo firmy je v Nemecku, offices in Slovakia, Slovak Republic", {}),
])
def test_languages_come_from_the_page(text: str, expected: dict[str, bool]) -> None:
    assert {lang: required for lang, (required, _) in languages_from_text(text).items()} == expected


def test_evidence_is_the_page_line_that_names_the_skill() -> None:
    text = "Kubernetes tím\nPožiadavky:\n- skúsenosti s k8s\n- znalosť Pythonu, REST APIs"
    assert find_evidence(name_pattern(["Kubernetes", "k8s"]), text) == "skúsenosti s k8s"  # requirements win
    assert find_evidence(name_pattern(["Python"]), text) == "znalosť Pythonu, REST APIs"
    assert find_evidence(name_pattern(["API"]), text) == "znalosť Pythonu, REST APIs"
    assert find_evidence(name_pattern(["Java"]), "JavaScript") is None
    assert find_evidence(name_pattern(["C"]), "C++ a C#") is None
    assert find_evidence(name_pattern([""]), text) is None


def test_every_skill_has_evidence_and_unsupported_ones_are_dropped() -> None:
    reply = GOOD | {"required_skills": ["Java", "Kubernetes", "Rust"], "nice_to_have_skills": ["Kafka", "Go"]}
    p, _ = extract(FakeClient([json.dumps(reply)]), PAGE_TEXT, "u")
    assert p.required_skills == ["Java", "Kubernetes", "English"] and p.nice_to_have_skills == ["Kafka"]
    assert p.skill_evidence == {"Java": "Java, spring boot, k8s", "Kubernetes": "Java, spring boot, k8s",
                                "English": "English (B2+)", "Kafka": "Výhodou je: Kafka"}
    assert p.unsupported_skills == ["Rust", "Go"]


def test_long_skill_names_are_kept_only_if_known() -> None:
    page = PAGE_TEXT + "\n- tool-use patterns design\n- dobré komunikačné schopnosti"
    reply = GOOD | {"required_skills": ["tool-use patterns design", "dobré komunikačné schopnosti"]}
    p, _ = extract(FakeClient([json.dumps(reply)]), page, "u")
    assert p.required_skills == ["Communication", "English"]


def test_title_from_markup_wins_over_the_model() -> None:
    p, _ = extract(FakeClient([json.dumps(GOOD)]), PAGE_TEXT, "u", page_title="Java vývojár (junior)")
    assert p.title == "Java vývojár (junior)" and p.seniority == "junior"


@pytest.mark.parametrize("html, title", [
    ('<h1>Iné</h1><h1 class="x"><span itemprop="title">Dev &amp; Ops\n (m/ž)</span></h1>', "Dev & Ops (m/ž)"),
    ("<h1>Open positions Technical</h1><h1>Security <b>Engineer</b></h1>", "Security Engineer"),
    ("<h1>Open positions</h1>", None), ("<p>no heading</p>", None),
])
def test_page_title(html: str, title: str | None) -> None:
    assert page_title(html) == title


# ------------------------------------------------------------------ quality

def test_quality_good_extraction_is_confident() -> None:
    posting, _ = extract(FakeClient([json.dumps(GOOD)]), PAGE_TEXT, "u")
    report = check(posting, PAGE_TEXT)
    assert report.issues == []
    assert report.confidence == 1.0 and not report.low_confidence


def test_quality_flags_hallucinations() -> None:
    bad = GOOD | {"title": "Senior Java Developer", "nice_to_have_skills": ["Rust"], "min_experience_years": 7,
                  "salary_min": 9999, "salary_max": None, "workplace_type": "on-site"}
    posting, _ = extract(FakeClient([json.dumps(bad)]), PAGE_TEXT, "u")
    report = check(posting, PAGE_TEXT)
    text = " | ".join(report.issues)
    assert report.low_confidence
    for expected in ["Rust", "title", "9999", "remote=false"]:
        assert expected in text
    assert "Rust" not in posting.nice_to_have_skills and posting.unsupported_skills == ["Rust"]
    assert posting.min_experience_years is None  # the page says 5, the model invented 7


def test_quality_flags_remote_contradiction() -> None:
    reply = GOOD | {"workplace_type": "on-site"}
    posting, _ = extract(FakeClient([json.dumps(reply)]), PAGE_TEXT, "u")
    report = check(posting, PAGE_TEXT)
    assert report.low_confidence  # the remote contradiction alone already makes the record doubtful


@pytest.mark.parametrize("line, expected", [
    ("2 500 - 3 795 EUR/mesiac", (2500, 3795)),
    ("- základná mzda od 1 800 €, v závislosti od skúseností", (1800, None)),
    ("Od 1 500 EUR/mesiacfinálna výška mzdy závisí", (1500, None)),
    ("€2,500/month - €3,500/month", (2500, None)),
    ("Stravné lístky 5 EUR", (None, None)),
])
def test_salary_from_text(line: str, expected: tuple) -> None:
    assert salary_from_text("Pozícia\n" + line) == expected


def test_hourly_rate_is_not_a_monthly_salary() -> None:
    hourly = GOOD | {"salary_min": 40, "salary_max": 45}
    posting, _ = extract(FakeClient([json.dumps(hourly)]), "Programátor\n40 - 45 EUR/hour", "u")
    assert (posting.salary_min, posting.salary_max, posting.salary_currency) == (None, None, None)


def test_missed_salary_is_filled_by_rule() -> None:
    no_salary = GOOD | {"salary_min": None, "salary_max": None, "salary_currency": None}
    posting, _ = extract(FakeClient([json.dumps(no_salary)]), PAGE_TEXT, "u")
    assert (posting.salary_min, posting.salary_max, posting.salary_currency) == (3000, 4200, "EUR")
    only_min = GOOD | {"salary_max": None}
    posting, _ = extract(FakeClient([json.dumps(only_min)]), PAGE_TEXT, "u")
    assert posting.salary_max == 4200


# ------------------------------------------------------------------ html + run

def test_html_to_text_drops_chrome() -> None:
    html = ("<html><head><style>.x{}</style><title>T</title></head><body><nav>Menu</nav>"
            "<h1>Senior QA</h1><ul><li>Selenium</li><li>Jira</li></ul><footer>©</footer></body></html>")
    assert html_to_text(html) == "Senior QA\n- Selenium\n- Jira"


def test_run_writes_jsonl_and_resumes(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    (raw / "profesia").mkdir(parents=True)
    (raw / "profesia" / "1.html").write_text(f"<p>{PAGE_TEXT}</p>", encoding="utf-8")
    (raw / "profesia" / "index.json").write_text(json.dumps([
        {"site": "profesia", "id": "1", "url": "http://localhost:8001/offer/1.html", "file": "profesia/1.html"},
    ]), encoding="utf-8")
    out = tmp_path / "parsed"

    assert run(FakeClient([json.dumps(GOOD)]), raw_dir=raw, out_dir=out) == (1, 0)
    rec = json.loads((out / "jobs.jsonl").read_text(encoding="utf-8"))
    assert rec["source_url"] == "http://localhost:8001/offer/1.html"
    assert rec["model"] == "fake" and rec["confidence"] == 1.0
    assert run(FakeClient([]), raw_dir=raw, out_dir=out) == (0, 0)

    changed_page = PAGE_TEXT.replace(GOOD["title"], "Senior QA Engineer")
    (raw / "profesia" / "1.html").write_text(f"<p>{changed_page}</p>", encoding="utf-8")
    updated = GOOD | {"title": "Senior QA Engineer"}
    assert run(FakeClient([json.dumps(updated)]), raw_dir=raw, out_dir=out) == (1, 0)
    current = (out / "jobs.jsonl").read_text(encoding="utf-8")
    assert json.loads(current)["title"] == updated["title"]
    assert json.loads(current)["text_hash"] != rec["text_hash"]
    assert run(FakeClient(["broken"] * 3), raw_dir=raw, out_dir=out, force=True) == (0, 1)
    assert (out / "errors.jsonl").exists()
    assert (out / "jobs.jsonl").read_text(encoding="utf-8") == current


def test_run_adopts_hash_for_records_parsed_before_hashes(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    (raw / "profesia").mkdir(parents=True)
    (raw / "profesia" / "1.html").write_text(f"<p>{PAGE_TEXT}</p>", encoding="utf-8")
    url = "http://localhost:8001/offer/1.html"
    (raw / "profesia" / "index.json").write_text(json.dumps([
        {"site": "profesia", "id": "1", "url": url, "file": "profesia/1.html"},
    ]), encoding="utf-8")
    out = tmp_path / "parsed"
    out.mkdir()
    (out / "jobs.jsonl").write_text(json.dumps({"source_url": url, "title": "old"}) + "\n", encoding="utf-8")
    assert run(FakeClient([]), raw_dir=raw, out_dir=out) == (0, 0)  # no LLM call
    rec = json.loads((out / "jobs.jsonl").read_text(encoding="utf-8"))
    assert rec["title"] == "old" and len(rec["text_hash"]) == 64


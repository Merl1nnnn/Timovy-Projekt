import json
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from parser.extract import ExtractionError, extract
from parser.html_text import html_to_text, page_title
from parser.normalize import detect_language, normalize, normalize_location, normalize_skill, salary_from_text
from parser.quality import check
from parser.rules import (MAX_QUOTE_CHARS, check_experience, excerpt, is_trait, languages_from_text, name_pattern,
                          salary_label,
                          role_from_title, seniority_from_experience, seniority_from_title)
from parser.sections import marked_nice, place_skill, split_sections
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
    "workplace_type": "hybrid", "employment_type": "full_time", "specialization": "Backend", "ai_focus": False,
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
    n = normalize(ex, "u", PAGE_TEXT + "\n- dobré komunikačné schopnosti\n- JavaScript, TypeScript (a plus)")
    assert n.required_skills == ["JavaScript", "Communication", "English"]  # English comes from the page rule
    assert n.nice_to_have_skills == ["TypeScript"]  # duplicate of a required skill removed


@pytest.mark.parametrize("lines, expected", [
    ("Požiadavky:\n- dobré komunikačné schopnosti", ("required", "dobré komunikačné schopnosti")),
    ("Requirements:\n- Excellent communication and stakeholder management skills", ("required", None)),
    ("Requirements:\n- Ability to communicate clearly with business users", ("required", None)),
    ("Výhodou je:\n- komunikatívnosť", ("nice", "komunikatívnosť")),
    ("Requirements:\n- Strong communication skills are an advantage", ("nice", None)),
    # Duties and benefits are not requirements; a network protocol is not a soft skill
    ("Náplň práce:\n- komunikácia so zákazníkmi a dobré komunikačné schopnosti", None),
    ("Ponúkame:\n- krátke komunikačné kanály", None),
    ("Požiadavky:\n- sieťová komunikácia, TCP/IP", None),
    # A language level is a language requirement
    ("Požiadavky:\n- Anglický jazyk na komunikatívnej úrovni", None),
    ("Požiadavky:\n- komunikatívna znalosť anglického jazyka", None),
    ("Požiadavky:\n- Schopnosť komunikovať v angličtine pri technických diskusiách", None),
])
def test_communication_comes_from_the_requirements(lines: str, expected: tuple[str, str | None] | None) -> None:
    ex = JobExtraction(**(GOOD | {"required_skills": ["Java"], "nice_to_have_skills": []}))
    n = normalize(ex, "u", "Java\n" + lines)
    rule = [r for r in n.skills_raw if r.raw == "Communication"]
    if expected is None:
        assert "Communication" not in n.required_skills + n.nice_to_have_skills and not rule
        return
    listed, quote = expected
    assert "Communication" in (n.required_skills if listed == "required" else n.nice_to_have_skills)
    assert (rule[0].source, rule[0].list) == ("rule", listed)
    assert n.skill_evidence["Communication"] == (quote or lines.split("\n- ")[1])


@pytest.mark.parametrize("heading, section", [
    ("ABOUT YOU", "required"), ("Required Experience:", "required"), ("Work Experience", "required"),
    ("The successful candidate has:", "required"), ("What you need to have:", "required"),
    ("Čo od vás čakáme", "required"), ("Tvoj talent u nás zahviezdi, ak:", "required"),
    # These introduce duties or the company
    ("Čo od Vás budeme očakávať?", "duties"), ("The successful candidate will be responsible for:", "duties"),
    ("About us", "company"),
])
def test_headings_that_introduce_the_candidate(heading: str, section: str) -> None:
    lines = split_sections(f"Náplň práce\n- rozvoj systémov\n{heading}\n- SQL")
    assert lines[-1].section == section


def test_communication_from_the_model_is_not_added_twice() -> None:
    ex = JobExtraction(**(GOOD | {"required_skills": ["Java", "Communication"], "nice_to_have_skills": []}))
    n = normalize(ex, "u", "Requirements:\n- Java\n- Communication skills")
    assert n.required_skills.count("Communication") == 1
    assert [r.source for r in n.skills_raw if r.skill == "Communication"] == ["llm"]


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


def test_page_decides_between_the_lists() -> None:
    text = ("Who we're looking for:\n- Azure\n- dbt – a plus\n- Airflow (bonus)\n- Kafka (výhodou)\n- SQL\n"
            "Nice to have:\n- Docker\nWhat we offer\n- Multisport")
    reply = GOOD | {"required_skills": ["Azure", "dbt", "Airflow", "Kafka", "Docker", "Multisport"],
                    "nice_to_have_skills": ["SQL"]}
    p, _ = extract(FakeClient([json.dumps(reply)]), text, "u")
    assert p.required_skills == ["Azure", "SQL"]
    assert p.nice_to_have_skills == ["dbt", "Airflow", "Kafka", "Docker"]
    assert p.unsupported_skills == ["Multisport"]  # only among benefits


@pytest.mark.parametrize("line, nice, required", [
    ("Experience with Workday is an advantage.", ["Workday"], []),
    ("Java Spring, Spring Boot on a pro level, Apache Wicket (optional).", ["Apache Wicket"], ["Spring Boot"]),
    ("Skúsenosti s migráciami na SAP S/4HANA sú výhodou.", ["SAP S/4HANA"], []),
    ("Experience with RAP, SAP BTP or SAPUI5 is an advantage.", ["RAP", "SAP BTP", "SAPUI5"], []),
    ("Confident knowledge of SQL. Databricks or Python is a plus.", ["Databricks", "Python"], ["SQL"]),
    ("MS Office, najmä Excel; skúsenosť s ARIBA, SRM alebo inými je výhodou", ["ARIBA", "SRM"], ["Excel"]),
    ("Výhodou je znalosť Kafka, Docker", ["Kafka", "Docker"], []),
    ("Kafka and RabbitMQ, with a basic understanding of brokers, is an advantage.", ["Kafka", "RabbitMQ"], []),
    ("Java, Kafka is a plus", ["Kafka"], ["Java"]),
    ("Kafka výhodou, Java", ["Kafka"], ["Java"]),
    ("Java, CI/CD is a plus", ["CI/CD"], ["Java"]),
    ("Java a SQL", [], ["Java", "SQL"]),
])
def test_marked_nice_in_a_sentence(line: str, nice: list[str], required: list[str]) -> None:
    for skill in nice:
        assert marked_nice(name_pattern([skill]), line), skill
    for skill in required:
        assert not marked_nice(name_pattern([skill]), line), skill


def test_split_sections() -> None:
    text = ("Dev\nNáplň práce, právomoci a zodpovednosti\n- práca s Java\nZamestnanecké výhody, benefity\n- Multisport\n"
            "Požiadavky na zamestnanca\n- SQL\nCertifikát výhodou\n- Git\nVýhodou je:\n- Kafka\nInzerujúca spoločnosť\nX")
    sections = {line.text: line.section for line in split_sections(text)}
    assert sections["Dev"] == "other" and sections["- práca s Java"] == "duties"
    assert sections["- Multisport"] == "benefits" and sections["- SQL"] == "required"
    assert sections["- Git"] == "required"  # "Certifikát výhodou" is an item, not a heading
    assert sections["- Kafka"] == "nice" and sections["X"] == "company"
    two_lines = {line.text: line.section for line in split_sections("WHAT WE\nEXPECT\n• SQL\nWHAT WE\nOFFER\n• Gym")}
    assert two_lines["• SQL"] == "required" and two_lines["• Gym"] == "benefits"


def test_duties_are_kept_when_the_page_has_no_requirements_section() -> None:
    lines = split_sections("Náplň práce\n- vývoj v Java")
    assert place_skill(name_pattern(["Java"]), lines).kind == "unknown"
    lines = split_sections("Náplň práce\n- vývoj v Java\nPožiadavky\n- SQL")
    assert place_skill(name_pattern(["Java"]), lines).kind == "outside"


def test_traits_are_not_skills() -> None:
    for trait in ["Problem-solving", "Team player", "Zodpovednosť", "Analytické myslenie", "Time-management"]:
        assert is_trait(trait)
    for skill in ["Communication", "Analytics", "Google Analytics", "Project management", "Testing", "Scrum"]:
        assert not is_trait(skill)


def test_long_quotes_are_cut_around_the_mention() -> None:
    line = "- " + "slovo " * 100 + "Kafka " + "koniec " * 100
    quote = excerpt(line, lambda text: "Kafka" in text)
    assert "Kafka" in quote and quote.startswith("… ") and quote.endswith(" …") and len(quote) <= MAX_QUOTE_CHARS
    assert excerpt("- Kafka (výhodou)", lambda text: "Kafka" in text) == "Kafka (výhodou)"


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
def test_seniority_from_the_title(title: str, level: str | None) -> None:
    assert seniority_from_title(title) == level


@pytest.mark.parametrize("years, level", [(None, None), (0, "junior"), (1, "junior"), (2, "medior"), (4, "medior"),
                                          (5, "senior"), (6, "senior"), (7, "lead"), (15, "lead")])
def test_seniority_from_experience_follows_the_annotation_rule(years: int | None, level: str | None) -> None:
    assert seniority_from_experience(years) == level


@pytest.mark.parametrize("title, years, page, level, source", [
    ("Senior Java vývojár (m/ž)", 2, "- min. 2 roky praxe", "senior", "title"),  # the title wins
    ("Java vývojár (m/ž)", 3, "- min. 3 roky praxe", "medior", "experience"),
    ("Java vývojár (m/ž)", None, "Pozícia je vhodná pre\nabsolventa", "junior", "experience"),
    ("Java vývojár (m/ž)", None, "", None, None),
])
def test_seniority_is_derived_from_experience_and_marked(title: str, years: int | None, page: str,
                                                        level: str | None, source: str | None) -> None:
    reply = GOOD | {"title": title, "min_experience_years": years, "required_skills": [], "nice_to_have_skills": []}
    posting, _ = extract(FakeClient([json.dumps(reply)]), f"{title}\nPožadujeme:\n{page}", "u")
    assert (posting.seniority, posting.seniority_source) == (level, source)


@pytest.mark.parametrize("title, model_role, role", [
    ("SAP Consultant (m/f) - Controlling", "Data/BI/ML", "ERP/CRM"),
    ("Senior Backend Test Automation Engineer", "Backend", "QA/Testing"),
    ("SOC analytik / analytička L1 - Kybernetická Bezpečnosť", "Support", "Security"),
    ("IT Administrátor/ka L2", "Support", "Sysadmin/Network"),
    ("Referent/ka podpory IT služieb", "Management/Analysis", "Management/Analysis"),  # no rule: the model decides
    ("Java Developer", "Backend", "Backend"),
])
def test_unambiguous_titles_set_the_role(title: str, model_role: str, role: str) -> None:
    assert role_from_title(title) in (role, None)
    reply = GOOD | {"title": title, "specialization": model_role, "required_skills": [], "nice_to_have_skills": []}
    posting, _ = extract(FakeClient([json.dumps(reply)]), title, "u")
    assert posting.specialization == role


def test_ai_focus_comes_from_the_model_and_old_roles_are_refused() -> None:
    reply = GOOD | {"ai_focus": True, "required_skills": [], "nice_to_have_skills": []}
    posting, _ = extract(FakeClient([json.dumps(reply)]), PAGE_TEXT, "u")
    assert posting.ai_focus is True
    with pytest.raises(ExtractionError):  # "Java" is no longer a role
        extract(FakeClient([json.dumps(GOOD | {"specialization": "Java"})] * 3), PAGE_TEXT, "u")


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
    lines = split_sections("Kubernetes tím\nPožiadavky:\n- skúsenosti s k8s\n- znalosť Pythonu, REST APIs\n- UX vo Figme")

    def quote(*names: str) -> str | None:
        return place_skill(name_pattern(list(names)), lines).quote

    assert quote("Kubernetes", "k8s") == "skúsenosti s k8s"  # requirements win over the first mention
    assert quote("Python") == quote("API") == "znalosť Pythonu, REST APIs"
    assert quote("Figma") == "UX vo Figme"
    assert quote("Java") is None and quote("") is None
    assert not name_pattern(["Java"]).search("javascript") and not name_pattern(["C"]).search("c++ a c#")


def test_every_skill_has_evidence_and_unsupported_ones_are_dropped() -> None:
    reply = GOOD | {"required_skills": ["Java", "Kubernetes", "Rust"], "nice_to_have_skills": ["Kafka", "Go"]}
    p, _ = extract(FakeClient([json.dumps(reply)]), PAGE_TEXT, "u")
    assert p.required_skills == ["Java", "Kubernetes", "English"] and p.nice_to_have_skills == ["Kafka"]
    assert p.skill_evidence == {"Java": "Java, spring boot, k8s", "Kubernetes": "Java, spring boot, k8s",
                                "English": "English (B2+)", "Kafka": "Výhodou je: Kafka"}
    assert p.unsupported_skills == ["Rust", "Go"]


def test_raw_skills_keep_every_llm_name_and_why_it_was_left_out() -> None:
    reply = GOOD | {"required_skills": ["java", "k8s", "Rust", "3+ years", "English", "team player",
                                        "writing long documentation for the whole team"],
                    "nice_to_have_skills": ["Apache Kafka"]}
    p, _ = extract(FakeClient([json.dumps(reply)]), PAGE_TEXT, "u")
    got = {(r.raw, r.source, r.llm_list, r.skill, r.status, r.list) for r in p.skills_raw}
    assert got == {
        ("java", "llm", "required", "Java", "kept", "required"),
        ("k8s", "llm", "required", "Kubernetes", "kept", "required"),
        ("Rust", "llm", "required", "Rust", "unsupported", None),
        ("3+ years", "llm", "required", None, "experience", None),
        ("English", "llm", "required", "English", "language", None),
        ("team player", "llm", "required", "team player", "trait", None),
        ("writing long documentation for the whole team", "llm", "required", None, "too_long", None),
        ("Apache Kafka", "llm", "nice", "Kafka", "kept", "nice"),
        ("English", "rule", None, "English", "kept", "required"),
    }
    kept = {r.skill: r.quote for r in p.skills_raw if r.status == "kept"}
    assert kept == p.skill_evidence  # the raw list agrees with the published lists and quotes
    assert {r.skill for r in p.skills_raw if r.list == "required"} == set(p.required_skills)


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
    for expected in ["Rust", "title", "remote=false"]:
        assert expected in text
    assert "Rust" not in posting.nice_to_have_skills and posting.unsupported_skills == ["Rust"]
    assert posting.min_experience_years is None  # the page says 5, the model invented 7
    assert (posting.salary_min, posting.salary_max) == (3000, 4200)  # Profesia's salary field replaces 9999
    # Without that field an invented salary is still flagged.
    page = PAGE_TEXT.replace("Základná zložka mzdy (brutto)\n3 000 – 4 200 EUR/mesiac\n", "")
    posting, _ = extract(FakeClient([json.dumps(bad)]), page, "u")
    assert "salary 9999 not found in text" in check(posting, page).issues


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


@pytest.mark.parametrize("line, expected", [
    ("2 500 - 3 800 EUR/monthHigher salary expectations can be discussed", (2500, 3800, "month")),
    ("Od 1 500 EUR/mesiacfinálna výška mzdy závisí", (1500, None, "month")),
    ("1 378,09 EUR/mesiacHrubá základná mzda 1.378,09 €.", (1378, None, "month")),
    ("Základná zložka mzdy (brutto): 2 545 EUR/mesiac", (2545, None, "month")),
    ("40 - 45 EUR/hod", (40, 45, "hour")),
    ("We are part of Erste Group with more than 2,500 branches. 3 000 EUR bonus", None),
])
def test_salary_label(line: str, expected: tuple | None) -> None:
    assert salary_label("Pozícia\nZákladná zložka mzdy (brutto)\n" + line) == expected


SALARY_PAGE = """Programátor
Základná zložka mzdy (brutto)
{label}
{text}
Požadujeme:
- Java"""


@pytest.mark.parametrize("label, text, model, expected", [
    # gross field beats a net sum the model picked
    ("1 378,09 EUR/mesiac", "Ponúkaný nástupný plat čisté 1050 € + 80,00 € stravné.", (1050, None), (1378, None)),
    # the model's upper bound stays when the page writes it
    ("2 800 EUR/mesiac", "2800 - 4300 € btt mesačne + mesačné odmeny", (2800, 4300), (2800, 4300)),
    # ... and the range written on the page is used when the model gave no upper bound (seen on real data)
    ("2 800 EUR/mesiac", "2800 - 4300 € btt mesačne + mesačné odmeny", (2800, None), (2800, 4300)),
    # ... but not an invented one, nor one equal to the base
    ("2 240 EUR/mesiac", "Základná hrubá mesačná mzda v minimálnej výške 1.950 EUR", (1950, 2740), (2240, None)),
    ("2 545 EUR/mesiac (brutto)*", "Základná mesačná mzda vo výške 2 250 EUR.", (2250, 2545), (2545, None)),
    # a stipend is not a monthly salary, and a one-off prize is not either
    # an hourly field means no monthly salary, even when the model reads "9,5" as 9500 (seen on real data)
    ("From 9,5 EUR/hour", "Trainee program", (9500, None), (None, None)),
    ("250 EUR/mesiac", "Projekt môže získať jednorazovú odmenu vo výške 1 000 €", (1000, None), (None, None)),
])
def test_profesia_salary_field_wins(label: str, text: str, model: tuple, expected: tuple) -> None:
    page = SALARY_PAGE.format(label=label, text=text)
    reply = GOOD | {"title": "Programátor", "required_skills": ["Java"], "nice_to_have_skills": [],
                    "salary_min": model[0], "salary_max": model[1]}
    posting, _ = extract(FakeClient([json.dumps(reply)]), page, "u")
    assert (posting.salary_min, posting.salary_max) == expected


@pytest.mark.parametrize("label, flagged", [("Od 2 000 EUR/mesiac", False), ("2 000 - 3 000 EUR/mesiac", True)])
def test_salary_range_flag_follows_the_profesia_field(label: str, flagged: bool) -> None:
    page = SALARY_PAGE.format(label=label, text="We are part of Erste Group with more than 2,500 branches "
                                                "and an annual bonus up to 8 400 EUR.")
    reply = GOOD | {"title": "Programátor", "required_skills": ["Java"], "nice_to_have_skills": [],
                    "salary_min": 2000, "salary_max": None}
    posting, _ = extract(FakeClient([json.dumps(reply)]), page, "u")
    posting = posting.model_copy(update={"salary_max": None})
    issues = check(posting, page).issues
    assert any("salary_max not extracted" in i for i in issues) is flagged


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


def test_run_takes_collected_postings_in_batches_newest_active_first(tmp_path: Path) -> None:
    raw, out = tmp_path / "raw", tmp_path / "parsed"
    (raw / "profesia").mkdir(parents=True)
    entries = []
    for jid, first_seen, removed in (("old", "2026-12-01", None), ("gone", "2026-12-14", "2026-12-15"),
                                     ("new", "2026-12-14", None), ("known", "2026-12-15", None)):
        (raw / "profesia" / f"{jid}.html").write_text(f"<p>{PAGE_TEXT}</p>", encoding="utf-8")
        entries.append({"site": "profesia", "id": jid, "url": f"http://x/{jid}", "file": f"profesia/{jid}.html",
                        "first_seen": first_seen, "removed_at": removed})
    (raw / "profesia" / "index.json").write_text(json.dumps(entries), encoding="utf-8")
    digest = sha256(html_to_text(f"<p>{PAGE_TEXT}</p>").encode("utf-8")).hexdigest()

    def batch(limit: int) -> list[str]:
        run(FakeClient([json.dumps(GOOD)] * limit), raw_dir=raw, out_dir=out, limit=limit, newest_first=True,
            known={"http://x/known": digest, "http://x/old": "an older text"})
        return [json.loads(line)["id"] for line in (out / "jobs.jsonl").read_text(encoding="utf-8").splitlines()]

    assert batch(1) == ["new"]
    assert batch(2) == ["new", "old", "gone"]  # continues; "known" has the same text elsewhere, "old" does not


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


"""Deterministic post-LLM normalization: technology aliases, cities, list consistency.

The alias dictionary is separate from the mock site generator (mock_sites/vocab.py) and lists
commonly used name variants, not the generator's specific templates.
"""

import re

from parser.rules import (amount_in_text, check_experience, fold, is_trait, languages_from_text, name_pattern,
                          role_from_title, salary_label, seniority_from_experience, seniority_from_title)
from parser.schema import JobExtraction, JobPosting, RawSkill
from parser.sections import Line, Placement, communication_requirement, place_skill, split_sections

# Canonical name -> spelling variants (case-insensitive comparison).
CANONICAL: dict[str, list[str]] = {
    "JavaScript": ["js", "javascript", "java script", "ecmascript", "es6"],
    "TypeScript": ["ts", "typescript"],
    "Python": ["python3", "python 3", "py"],
    "Java": ["java 17", "java 21", "java se"],
    "Kubernetes": ["k8s", "kubernetes", "openshift/kubernetes"],
    "Docker": ["docker", "dockerfile", "containers (docker)"],
    "PostgreSQL": ["postgres", "postgresql", "postgressql", "postgresql database", "psql"],
    "Spring Boot": ["spring boot", "springboot", "spring-boot"],
    "React": ["react", "reactjs", "react.js"],
    "Vue.js": ["vue", "vuejs", "vue.js", "vue 3"],
    "Angular": ["angular", "angularjs"],
    "Next.js": ["nextjs", "next.js"],
    "Node.js": ["node", "nodejs", "node.js"],
    "Apache Spark": ["spark", "apache spark", "pyspark"],
    "Airflow": ["apache airflow", "airflow"],
    "Kafka": ["apache kafka", "kafka"],
    "GitLab CI": ["gitlab ci", "gitlab ci/cd", "gitlab-ci", "gitlab pipelines"],
    "Terraform": ["terraform", "tf"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure", "ms azure", "microsoft azure"],
    "Power BI": ["power bi", "powerbi", "pbi"],
    "SQL": ["sql", "t-sql", "sql queries"],
    "REST API": ["rest", "rest api", "rest apis", "restful", "restful api", "restful apis"],
    "Microservices": ["microservices", "microservice architecture", "mikroslužby", "microservice"],
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3"],
    "Selenium": ["selenium", "selenium webdriver"],
    "Linux": ["linux", "unix/linux", "linux/unix"],
    "Bash": ["bash", "shell", "shell scripting", "bash scripting"],
    "Git": ["git", "version control (git)"],
    "Pandas": ["pandas"],
    "Jest": ["jest"],
    "Jenkins": ["jenkins"],
    "Grafana": ["grafana"],
    "Prometheus": ["prometheus"],
    "Ansible": ["ansible"],
    "dbt": ["dbt", "data build tool"],
    "Snowflake": ["snowflake"],
    "Databricks": ["databricks"],
    "Cypress": ["cypress"],
    "Playwright": ["playwright"],
    "Postman": ["postman"],
    "JMeter": ["jmeter", "apache jmeter"],
    "Jira": ["jira"],
    "Redux": ["redux"],
    "Webpack": ["webpack"],
    "Django": ["django"],
    "FastAPI": ["fastapi", "fast api"],
    "Flask": ["flask"],
    "Celery": ["celery"],
    "Redis": ["redis"],
    "Hibernate": ["hibernate", "jpa/hibernate"],
    "Oracle": ["oracle", "oracle db", "oracle database"],
    "Maven": ["maven"],
    # non-technical skills
    "English": ["english", "angličtina", "anglický jazyk", "english language", "fluent english"],
    "Slovak": ["slovak", "slovenčina", "slovak language", "slovak or czech", "slovenský jazyk"],
    "German": ["german", "nemčina", "nemecký jazyk", "german language"],
    "Scrum": ["scrum", "agile", "agile/scrum", "agilný vývoj", "agile scrum", "scrum/agile"],
    "Communication": ["communication", "communication skills", "komunikatívnosť",
                      "komunikačné schopnosti", "strong communication skills"],
}
# Set by the rule parser/rules.py:languages_from_text, not by the LLM.
LANGUAGES = {"English", "German", "Slovak"}
SOFT_SKILLS = LANGUAGES | {"Scrum", "Communication"}
# Word stems (without diacritics) for recognising non-technical skills in free-form wording.
SOFT_STEMS: dict[str, list[str]] = {
    "Slovak": ["slovak", "slovensk", "slovencin"],
    "German": ["german lang", "nemeck", "nemcin"],
    "English": ["english", "anglick", "anglictin"],
    "Scrum": ["scrum", "agil"],
    "Communication": ["communicat", "komunika"],
}

_LOOKUP: dict[str, str] = {}
for canon, variants in CANONICAL.items():
    _LOOKUP[canon.lower()] = canon
    for v in variants:
        _LOOKUP[v.lower()] = canon

CITIES = ["Bratislava", "Košice", "Žilina", "Prešov", "Nitra", "Banská Bystrica", "Trnava",
          "Trenčín", "Martin", "Poprad", "Trebišov", "Michalovce", "Zvolen", "Piešťany", "Prievidza",
          "Liptovský Mikuláš", "Ružomberok", "Spišská Nová Ves", "Humenné", "Komárno", "Nové Zámky", "Levice",
          "Lučenec", "Revúca", "Rimavská Sobota", "Považská Bystrica", "Dubnica nad Váhom", "Senica", "Skalica"]
CITY_ABBREV = {"ba": "Bratislava", "ke": "Košice", "za": "Žilina"}
REMOTE_WORDS = ["remote", "home office", "z domu", "anywhere"]


_CITY_BY_FOLD = {fold(c): c for c in CITIES}


# Marker suffixes the model sometimes copies along with the name: "Flask – a plus", "dbt (výhodou)".
_MARKER_SUFFIX = re.compile(r"\s*[–-]\s*(a plus|nice to have|plus|bonus|výhodou)\s*$", re.IGNORECASE)
# "2-4 years of professional experience", "min. 5 rokov praxe" are not skills.
_EXPERIENCE = re.compile(r"\d+\s*\+?\s*(?:[–-]\s*\d+\s*)?(?:years?|rok|rokov|roky)\b", re.IGNORECASE)


def is_experience(item: str) -> bool:
    return _EXPERIENCE.search(item) is not None


def normalize_skill(name: str) -> str:
    # Keep a leading dot: ".NET".
    raw = _MARKER_SUFFIX.sub("", name.strip().lstrip(",;:").rstrip(".,;:"))
    key = raw.lower()
    if key in _LOOKUP:
        return _LOOKUP[key]
    # "Kubernetes (k8s)", "English (B2+)", "Java 17+" -> retry without parentheses and suffixes
    base = re.sub(r"\s*\(.*?\)\s*", " ", raw).strip()
    base = re.sub(r"\s+[\d.+]+$", "", base).strip()  # only a version after a space: "Java 17+"; "TYPO3" stays intact
    if base.lower() in _LOOKUP:
        return _LOOKUP[base.lower()]
    # Non-technical skills in free text: "great communicator", "práca v Scrum tíme", "angličtina min. B2"
    folded = fold(base)
    for soft, stems in SOFT_STEMS.items():
        if any(stem in folded for stem in stems):
            return soft
    return base or raw


# How a page mentions a non-technical skill (stems: the wording is free).
_SOFT_MENTION: dict[str, re.Pattern[str]] = {
    "Scrum": re.compile(r"scrum|agil"),
    "Communication": re.compile(r"communicat|komunika"),
}


def find_skill(skill: str, raw: str, lines: list[Line]) -> Placement:
    """Where the page names a skill returned by the LLM (by its canonical name, an alias or as written)."""
    return place_skill(_SOFT_MENTION.get(skill) or name_pattern([skill, raw, *CANONICAL.get(skill, [])]), lines)


def dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item and item.lower() not in seen:
            seen.add(item.lower())
            out.append(item)
    return out


def normalize_location(location: str | None) -> str | None:
    # The model sometimes writes the JSON null as a string.
    if not location or location.strip().lower() in {"null", "none", "n/a", "-"}:
        return None
    for part in re.split(r"[,(/]| - | – ", location):
        key = fold(part).strip()
        if key in _CITY_BY_FOLD:
            return _CITY_BY_FOLD[key]
        if key in CITY_ABBREV:
            return CITY_ABBREV[key]
        for city_key, city in _CITY_BY_FOLD.items():  # "Bratislava - Staré Mesto", "Košice-Juh"
            if key.startswith(city_key):
                return city
    if any(w in fold(location) for w in REMOTE_WORDS):
        return None  # "Slovakia (Remote)", "Práca z domu": no city
    return location.strip()


# Function words for detecting the text language (without diacritics).
SK_STOPWORDS = {"a", "v", "na", "s", "so", "je", "pre", "sa", "z", "za", "do", "od", "aj", "alebo", "ktory",
                "ktora", "budes", "ako", "len", "cez", "sme", "ste", "pri", "po", "k", "vo", "uz", "mas",
                "tvoj", "nas", "nasich"}
EN_STOPWORDS = {"the", "and", "of", "to", "with", "for", "in", "you", "we", "our", "is", "are", "will",
                "your", "an", "at", "from", "who", "what", "or", "as"}
# Slovak text contains almost no English function words, while the Slovak site chrome
# (Profesia) adds SK words to English postings as well. So instead of a majority vote we use
# the share of EN words. On mock data: SK pages <= 0.29, EN pages >= 0.38.
EN_RATIO_THRESHOLD = 0.35


def detect_language(text: str) -> str:
    words = re.findall(r"[a-z]+", fold(text))
    sk = sum(w in SK_STOPWORDS for w in words)
    en = sum(w in EN_STOPWORDS for w in words)
    return "en" if en and en / (en + sk) >= EN_RATIO_THRESHOLD else "sk"


_AMOUNT = r"(\d{1,2}[  .,]?\d{3})"
_SALARY_RANGE = re.compile(_AMOUNT + r"\s*[-–]\s*(?:€\s*)?" + _AMOUNT + r"\s*(?:EUR|€)", re.IGNORECASE)
_SALARY_ONE = re.compile(r"(?:€\s*" + _AMOUNT + r"|" + _AMOUNT + r"\s*(?:EUR|€))", re.IGNORECASE)


def salary_from_text(page_text: str) -> tuple[int | None, int | None]:
    """Rule-based monthly salary: the first line with an EUR amount. A fallback for when the LLM missed it."""
    def num(s: str) -> int:
        return int(re.sub(r"\D", "", s))

    for line in page_text.splitlines():
        if not re.search(r"EUR|€", line, re.IGNORECASE):
            continue
        m = _SALARY_RANGE.search(line)
        if m and MIN_MONTHLY_SALARY <= num(m.group(1)) <= num(m.group(2)):
            return num(m.group(1)), num(m.group(2))
        m = _SALARY_ONE.search(line)
        if m and num(m.group(1) or m.group(2)) >= MIN_MONTHLY_SALARY:
            return num(m.group(1) or m.group(2)), None
    return None, None


def range_top(low: int, page_text: str) -> int | None:
    """Upper bound of a range the page writes from this base: "2800 - 4300 € btt" for a 2 800 EUR salary field."""
    for line in page_text.splitlines():
        if re.search(r"EUR|€", line, re.IGNORECASE):
            for m in _SALARY_RANGE.finditer(line):
                start, top = (int(re.sub(r"\D", "", g)) for g in m.groups())
                if start == low and top > low:
                    return top
    return None


MAX_RAW_WORDS = 5  # a longer "skill" is a duty sentence, not a skill
MIN_MONTHLY_SALARY = 300  # smaller amounts are hourly rates or bonuses
MAX_SKILL_WORDS = 2  # after normalisation, unless CANONICAL knows the name (gold: 2 of 71 longer ones were right)


def normalize(ex: JobExtraction, source_url: str, page_text: str, page_title: str | None = None) -> JobPosting:
    """Raw LLM extraction -> final JobPosting (canonical names, consistent lists, derived fields)."""
    lines = split_sections(page_text)
    evidence: dict[str, str] = {}
    unsupported: list[str] = []
    required: list[str] = []
    nice: list[str] = []
    raw_skills: list[RawSkill] = []  # every LLM skill with the reason it was kept or left out
    for items, listed, llm_list in ((ex.required_skills, required, "required"), (ex.nice_to_have_skills, nice, "nice")):
        for raw in items:
            def note(status: str, skill: str | None = None, quote: str | None = None) -> None:
                raw_skills.append(RawSkill(raw=raw, source="llm", llm_list=llm_list, skill=skill,  # type: ignore[arg-type]
                                           status=status, list=None, quote=quote))  # type: ignore[arg-type]

            if is_experience(raw):
                note("experience")
                continue
            if len(raw.split()) > MAX_RAW_WORDS:
                note("too_long")
                continue
            skill = normalize_skill(raw)
            if not skill:
                note("empty")
                continue
            if skill in LANGUAGES:
                note("language", skill)
                continue
            if is_trait(skill):
                note("trait", skill)
                continue
            if len(skill.split()) > MAX_SKILL_WORDS and skill not in CANONICAL:
                note("too_long", skill)
                continue
            place = find_skill(skill, raw, lines)
            if place.quote is None or place.kind == "outside":
                unsupported.append(skill)
                note("unsupported", skill, place.quote)
                continue
            evidence[skill] = place.quote
            note("kept", skill, place.quote)
            # The page decides between the lists; the LLM only when the page does not say.
            {"required": required, "nice": nice}.get(place.kind, listed).append(skill)
    required = dedupe(required)
    nice = [s for s in dedupe(nice) if s.lower() not in {r.lower() for r in required}]
    final = {s.lower(): "required" for s in required} | {s.lower(): "nice" for s in nice}
    for item in raw_skills:
        if item.status == "kept" and item.skill:
            item.list = final.get(item.skill.lower())  # type: ignore[assignment]
    for language, (is_required, line) in languages_from_text(page_text).items():
        (required if is_required else nice).append(language)
        evidence[language] = line
        raw_skills.append(RawSkill(raw=language, source="rule", llm_list=None, skill=language, status="kept",
                                   list="required" if is_required else "nice", quote=line))
    communication = communication_requirement(lines)
    if communication and "communication" not in {s.lower() for s in required + nice}:
        is_required, line = communication
        (required if is_required else nice).append("Communication")
        evidence["Communication"] = line
        raw_skills.append(RawSkill(raw="Communication", source="rule", llm_list=None, skill="Communication",
                                   status="kept", list="required" if is_required else "nice", quote=line))
    title = page_title or ex.title.strip()
    salary_min, salary_max, currency = ex.salary_min, ex.salary_max, ex.salary_currency
    label = salary_label(page_text)
    if label and label.period == "month":
        # Profesia's own field is the gross base: it beats a net sum or a one-off bonus the model may pick.
        # The model's upper bound stays if the page writes it ("2 800 EUR/mesiac" + "2800 - 4300 € btt").
        model_max = salary_max if salary_max and salary_max > label.low and amount_in_text(salary_max, page_text) else None
        # A range written on the page from the same base ("2800 - 4300 € btt") when the model gave no upper bound.
        salary_min, salary_max, currency = label.low, label.high or model_max or range_top(label.low, page_text), "EUR"
        if salary_min < MIN_MONTHLY_SALARY:  # a stipend or an hourly rate written per month
            salary_min = salary_max = currency = None
    elif label:
        # An hourly or yearly field: no monthly salary, whatever the model read ("9,5 EUR/hour" became 9500).
        salary_min = salary_max = currency = None
    else:
        if max(salary_min or 0, salary_max or 0) < MIN_MONTHLY_SALARY:  # no salary or an hourly rate
            salary_min = salary_max = currency = None
        rule_min, rule_max = salary_from_text(page_text)
        if salary_min is None and salary_max is None and rule_min is not None:
            salary_min, salary_max, currency = rule_min, rule_max, "EUR"
        elif salary_max is None and rule_max is not None and salary_min == rule_min:
            salary_max = rule_max
    location = normalize_location(ex.location)
    years = check_experience(ex.min_experience_years, page_text)
    # Level: the one the title names; otherwise derived from the stated years, and marked so.
    seniority, seniority_source = seniority_from_title(title), "title"
    if seniority is None:
        seniority, seniority_source = seniority_from_experience(years), "experience"
    return JobPosting(
        title=title,
        company=ex.company.strip(),
        # Keep the city even with workplace_type=remote: if the model named one, it is
        # usually on the page, and a wrong "remote" is caught separately by the quality check.
        # (Clearing it used to turn one model error into two: remote + a lost city.)
        location=location,
        remote=ex.workplace_type in ("hybrid", "remote"),
        employment_type=ex.employment_type,
        seniority=seniority,
        seniority_source=seniority_source if seniority else None,  # type: ignore[arg-type]
        # An unambiguous title ("SAP Consultant", "QA Tester") beats the model.
        specialization=role_from_title(title) or ex.specialization,  # type: ignore[arg-type]
        ai_focus=ex.ai_focus,
        required_skills=required,
        nice_to_have_skills=nice,
        skill_evidence={s: evidence[s] for s in required + nice},
        unsupported_skills=dedupe(unsupported),
        skills_raw=raw_skills,
        min_experience_years=years,
        education=ex.education,
        salary_min=salary_min,
        salary_max=salary_max,
        salary_currency=currency,
        summary=" ".join(ex.summary.split()),
        language=detect_language(page_text),
        source_url=source_url,
    )

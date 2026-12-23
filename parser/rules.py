"""Deterministic rules for facts that qwen2.5:7b gets wrong but that are stated plainly on the page.

Measured on the real gold set: the model invents a seniority and a number of years when the page gives none,
and it returns English for only 5 of the 40 postings that require it. Rules only report what the text says.
"""

import re
import unicodedata
from typing import Callable, NamedTuple


def fold(s: str) -> str:
    """Lowercase without diacritics: 'Košice' -> 'kosice'."""
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower()


# ------------------------------------------------------------------ seniority

# Order matters: "Medior / Senior" is annotated with the lower level, "Senior Team Lead" is a lead.
_SENIORITY: list[tuple[str, re.Pattern[str]]] = [
    ("lead", re.compile(r"\b(?:lead|leader|principal|head of|director|veduci|veduca|riaditel|riaditelka)\b")),
    ("junior", re.compile(r"\b(?:junior|jr|entry[- ]level|zacinajuci|zacinajuca|absolvent|graduate)\b")),
    ("medior", re.compile(r"\b(?:medior|mid)\b")),
    ("senior", re.compile(r"\b(?:senior|sr|skuseny|skusena)\b")),
]


def seniority_from_title(title: str) -> str | None:
    """Level named in the title; None if the title has no level."""
    t = fold(title)
    return next((level for level, pattern in _SENIORITY if pattern.search(t)), None)


def seniority_from_experience(years: int | None) -> str | None:
    """Annotation rule when the title names no level: 0-1 years junior, 2-4 medior, 5-6 senior, 7+ lead."""
    if years is None:
        return None
    return "junior" if years <= 1 else "medior" if years <= 4 else "senior" if years <= 6 else "lead"


# ------------------------------------------------------------------ role

# Only titles that leave no doubt; checked in this order ("Senior Backend Test Automation Engineer" is QA).
# On the 50 gold postings they fire on 29 titles, all right; the model decides the rest.
_ROLE_TITLE: list[tuple[str, re.Pattern[str]]] = [
    ("ERP/CRM", re.compile(r"\b(?:sap|abap|dynamics 365|anaplan|salesforce|s/4hana)\b")),
    ("Security", re.compile(r"security|kybernet|\bsoc\b")),
    ("QA/Testing", re.compile(r"\btester\b|\btestovac|\bqa\b|\btest (?:design|automation|engineer|analyst)")),
    ("DevOps/Cloud", re.compile(r"\bdevops\b|\bsre\b|site reliability")),
    ("Fullstack", re.compile(r"\bfull[ -]?stack\b")),
    ("Frontend", re.compile(r"\bfront[ -]?end\b")),
    ("Data/BI/ML", re.compile(r"\bdata (?:engineer|scientist|analyst)|\bbi\b|analytics engineer|"
                              r"machine learning engineer|\bml engineer")),
    ("Support", re.compile(r"application support|aplikacnej podpory|helpdesk|help desk|service desk")),
    ("Sysadmin/Network", re.compile(r"administrator|system admin|sietov|network engineer|spravca|spravkyna")),
]


def role_from_title(title: str) -> str | None:
    t = fold(title)
    return next((role for role, pattern in _ROLE_TITLE if pattern.search(t)), None)


# ------------------------------------------------------------------ experience

_NUMBER_WORDS = {
    1: "one|jeden|jedneho|jedna", 2: "two|dva|dvoch", 3: "three|tri|troch", 4: "four|styri|styroch",
    5: "five|pat|piatich", 6: "six|sest|siestich", 7: "seven|sedem|siedmich", 8: "eight|osem|osmich",
    9: "nine|devat|deviatich", 10: "ten|desat|desiatich",
}
# Total years first; the years in the particular field are used only if there is no total.
_YEARS_LABELS = [re.compile(r"^(?:pocet rokov praxe|number of years of experience):?$"),
                 re.compile(r"^(?:prax na pozicii/v oblasti|experience in the position/sector|pozadovana prax):?$")]
_SUITABLE_LABEL = re.compile(r"^(?:pozicia je vhodna pre|the job is suitable for):?$")
_GRADUATE = re.compile(r"absolventa|graduate")
_NO_EXPERIENCE = re.compile(
    r"\bbez praxe\b|\bprax (?:nie je potrebna|sa nevyzaduje)|"
    r"\bno (?:previous |prior )?experience (?:is )?(?:required|needed|necessary)|\b0\s*[-–]\s*\d+\s*(?:rok|year)")
MAX_YEARS = 40


def _value_after(lines: list[str], label: re.Pattern[str]) -> str | None:
    """Profesia prints a label on one line and its value on the next one."""
    for current, following in zip(lines, lines[1:]):
        if label.match(current.strip()):
            return following.strip().lstrip("- ")
    return None


def _years_stated(years: int, text: str) -> bool:
    number = rf"(?<![\d.,]){years}(?!\d)"
    if years in _NUMBER_WORDS:
        number = rf"(?:{number}|\b(?:{_NUMBER_WORDS[years]})\b)"
    # "3 roky", "5+ years", "2-4 years", "5 or more years", "3-rocna prax"
    return re.search(rf"{number}\s*\+?\s*(?:[-–]\s*\d+\s*\+?\s*)?(?:[a-z]+ ){{0,2}}-?(?:rok|roc|year)", text) is not None


def check_experience(years: int | None, page_text: str) -> int | None:
    """Keeps the model's number only if the page states it; otherwise the Profesia fields, otherwise None."""
    text = fold(page_text)
    lines = text.splitlines()
    if years and 0 < years <= MAX_YEARS and _years_stated(years, text):
        return years
    for label in _YEARS_LABELS:
        value = re.match(r"\d+(?!\d)", _value_after(lines, label) or "")
        if value and int(value.group()) <= MAX_YEARS:
            return int(value.group())
    suitable = _value_after(lines, _SUITABLE_LABEL)
    if (suitable and _GRADUATE.search(suitable)) or _NO_EXPERIENCE.search(text):
        return 0
    return None


# ------------------------------------------------------------------ quotes

MAX_QUOTE_CHARS = 220


def excerpt(line: str, mentions: Callable[[str], bool]) -> str:
    """The line without its bullet; a long paragraph is cut to the words around the mention."""
    line = line.lstrip("-•*·–\u200b ").strip()
    if len(line) <= MAX_QUOTE_CHARS:
        return line
    words = line.split()
    end = next((i for i in range(1, len(words) + 1) if mentions(" ".join(words[:i]))), len(words))
    first, last = max(0, end - 14), min(len(words), end + 12)
    return ("… " if first else "") + " ".join(words[first:last]) + (" …" if last < len(words) else "")


# ------------------------------------------------------------------ languages

NICE_MARKERS = ["vyhodou", "(plus)", "plusove body", "nice to have", "a plus", "(bonus)", "bonus points"]
_LANGUAGE_NICE = [*NICE_MARKERS, "advantage"]
_LANGUAGES: dict[str, re.Pattern[str]] = {
    "English": re.compile(r"\benglish\b|\banglick|\banglictin"),
    "German": re.compile(r"\bgerman\b|\bnemeck(?:y|eho|om|ym)\b|\bnemcin"),
    # "Slovak Republic" / "Slovak market" / "Slovensko" are not a language requirement.
    "Slovak": re.compile(r"\bslovencin|\bslovensk(?:y|eho|om|ym)(?:/\S+)? jazyk"
                         r"|\bslovak(?=\s*(?:language|or\b|and\b|[-–,;(/.:]|$))"),
}
# Mentions that say nothing about the requirement: in which language to send the CV, courses, pay bonuses.
_NOT_A_REQUIREMENT = re.compile(
    r"\bcv\b|zivotopis|\bresume\b|course|kurz|hodiny|lekcie|lessons|language bonus|jazykovy bonus")


def languages_from_text(page_text: str) -> dict[str, tuple[bool, str]]:
    """Language -> (required, the line that says so). An explicit "a plus" / "výhodou" makes it nice-to-have."""
    found: dict[str, tuple[bool, str]] = {}
    heading_is_nice = False
    for line in page_text.splitlines():
        folded = fold(line)
        bullet = line.startswith(("-", "•", "*"))
        if not bullet:
            heading_is_nice = any(m in folded for m in _LANGUAGE_NICE)
        if _NOT_A_REQUIREMENT.search(folded):
            continue
        for language, pattern in _LANGUAGES.items():
            for clause in re.split(r"[;,.]", folded):
                if not pattern.search(clause):
                    continue
                nice = (bullet and heading_is_nice) or any(m in clause for m in _LANGUAGE_NICE)
                if language not in found or (nice and found[language][0]):
                    found[language] = (not nice, excerpt(line, lambda text: pattern.search(fold(text)) is not None))
    return found


# ------------------------------------------------------------------ skill names on the page

# "znalosť Pythonu", "práca s Dockerom": Slovak case endings on a foreign name. "APIs": English plural.
_ENDING = "(?:s|u|e|a|y|om|ov|och|ami|mi)?"


def plain(s: str) -> str:
    """Letters, digits and + # only, so bullets, dashes and punctuation do not matter: "CI/CD" -> "ci cd"."""
    return " ".join(re.sub(r"[^\w+#]+", " ", fold(s)).split())


def name_pattern(names: list[str]) -> re.Pattern[str]:
    """Matches any of the names as whole words in text processed by plain."""
    parts = []
    for name in dict.fromkeys(filter(None, map(plain, names))):
        if not name[-1].isalpha() or len(name) < 3:
            ending = ""
        elif name[-1] == "a" and len(name) >= 4:  # "vo Figme", "znalosť Javy"
            name, ending = name[:-1], "(?:a|as|e|y|u|ou)"
        else:
            ending = _ENDING if len(name) >= 5 else "s?"
        parts.append(re.escape(name) + ending)
    return re.compile(rf"(?<![\w+#])(?:{'|'.join(parts)})(?![\w+#])" if parts else r"(?!)")


_TRAIT = re.compile(
    r"problem[- ]solv|team ?work|team player|timov|responsib|zodpovedn|samostatn|independen|analytick\w* (?:mysl|schop)|"
    r"analytic\w* (?:think|skill|mind)|^analytical$|critical thinking|time[- ]management|flexib|creativ|kreativ|"
    r"proactiv|proaktiv|spolahliv|reliab|dosledn|precizn|trpezliv|patien|empat|curios|zvedav|"
    r"organi[sz]a(?:tional|cne) (?:skill|schop)|attention to detail|detail[- ]orient|self[- ]|motivat|adaptab|"
    r"stres|ochota|willing|learning ability|continuous learning|collaborat|strategick\w* mysl|strategic think|"
    r"orientacia na")


def is_trait(skill: str) -> bool:
    """Personality traits are not skills. Communication is kept: normalisation turns it into a canonical skill."""
    return _TRAIT.search(fold(skill)) is not None


# ------------------------------------------------------------------ salary

class SalaryLabel(NamedTuple):
    low: int
    high: int | None
    period: str  # month | hour | year


_AMOUNT = r"(\d{1,3}(?:[  .]\d{3})+|\d+)(?:,\d{1,2})?"
# Profesia's own salary field, gross: "Od 1 500 EUR/mesiac", "2 500 - 3 800 EUR/month", "1 378,09 EUR/mesiac",
# also inline after its label: "Základná zložka mzdy (brutto): 2 545 EUR/mesiac".
_SALARY_LABEL = re.compile(rf"(?:^|:\s*)(?:(?:od|from)\s+)?{_AMOUNT}(?:\s*[-–]\s*{_AMOUNT})?\s*(?:EUR|€)\s*/\s*"
                           r"(mesiac|month|hodinu|hod|hour|rok|year)", re.IGNORECASE)
_PERIODS = {"mesiac": "month", "hodinu": "hour", "hod": "hour", "rok": "year"}


def salary_label(page_text: str) -> SalaryLabel | None:
    """The first salary field on the page; None if the page has none (about 1 in 13 Profesia postings)."""
    def num(s: str) -> int:
        return int(re.sub(r"\D", "", s))

    for line in page_text.splitlines():
        m = _SALARY_LABEL.search(line.strip())
        if m:
            low, high = num(m.group(1)), num(m.group(2)) if m.group(2) else None
            period = m.group(3).lower()
            return SalaryLabel(low, high if high and high > low else None, _PERIODS.get(period, period))
    return None


def amount_in_text(amount: int, page_text: str) -> bool:
    """Whether the page writes this amount: 4300, "4 300", "4,300", "4.300"."""
    s = f"{amount:,}"
    return any(v in page_text for v in {str(amount), s, s.replace(",", " "), s.replace(",", "."),
                                        s.replace(",", "\u00a0")})

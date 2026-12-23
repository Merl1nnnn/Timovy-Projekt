"""Where on the page a skill is named: which section, and whether the sentence marks it as nice-to-have.

Used after the LLM to correct its lists; the page text the LLM sees is not changed.
"""

import re
from typing import NamedTuple

from parser.rules import excerpt, fold, plain


class Line(NamedTuple):
    section: str  # "required" | "nice" | "duties" | "benefits" | "company" | "other"
    text: str


# Checked in this order: "Nice to have skills" is not a requirements heading, "What we offer" is not a duty.
_HEADINGS: list[tuple[str, re.Pattern[str]]] = [
    ("nice", re.compile(r"^(?:vyhodou(?: je| su)?|co je vyhodou|nice[- ]to[- ]haves?\b.*|bonus points|plusove body|preferred .*|"
                        r".*\b(?:would be|is|are) (?:a plus|an advantage):)$")),
    ("benefits", re.compile(r"benefit|zamestnanecke vyhody|\bponukame|co (?:ti|vam) ponuk|we (?:can )?offer|perks|"
                            r"za tvoju pracu|why (?:you|should)|preco (?:pracovat|sa k nam)|k tomu navyse|co ziskas")),
    ("company", re.compile(r"charakteristika spolocnosti|description of the company|inzerujuca spolocnost|^advertiser$|"
                           r"^about us$|^o nas$|^kto sme|who we are|similar career|podobne ponuky|o vyberovom konani|"
                           r"about the selection process|pocet zamestnancov|number of employees|adresa spolocnosti")),
    ("required", re.compile(r"poziadavk|pozadujeme|pozadovan|ocakavame|koho hladame|hladame\b|predpoklady|jazykove znalosti|"
                            r"ostatne znalosti|technicke zrucnosti|zrucnosti a|requirement|must[- ]have|we expect|"
                            r"looking for|you (?:will )?bring|you should bring|you will succeed|you check these|"
                            r"your (?:skills|expertise|profile)|required skills|technical skills|language skills|"
                            r"other knowledge|qualifications|idealny kandidat|mal[ /]?a? by si|technologicky stack|"
                            # "Co od vas budeme ocakavat" is left out on purpose: it introduces duties
                            r"^about you$|successful candidate (?:has|will have)|^(?:required|work) experience$|"
                            r"^experience & knowledge$|what you need to have|co od (?:vas|teba) cakame|"
                            r"talent u nas zahviezdi")),
    ("duties", re.compile(r"napln(?:ou)? prace|pracovna napln|pravomoci|responsibilit|duties|will you do|you.ll do|you will do|"
                          r"what to do|budes? robit|budes? venovat|tvojou (?:ulohou|naplnou)|vasou (?:ulohou|naplnou)|"
                          r"co ta (?:u nas |na tejto pozicii )?caka|vyzvy|your role|tvoja rola|about the (?:role|position)|"
                          r"popis prace|information about the position|informacie o pracovnom mieste|^purpose$")),
]
MAX_HEADING_WORDS = 8
_BULLETS = ("-", "•", "*", "·", "–", "\u200b-")


def _heading(text: str) -> str | None:
    # "X výhodou" without a colon is an item of a list, not the heading of one.
    if re.search(r"\bvyhodou\s*:$", fold(text).strip()):
        return "nice"
    key = fold(text).strip(" :!?.-–\u200b")
    return next((name for name, pattern in _HEADINGS if pattern.search(key)), None)


def split_sections(page_text: str) -> list[Line]:
    """Labels each line with the section of the last recognised heading above it."""
    lines = page_text.splitlines()
    out: list[Line] = []
    section = "other"
    for i, line in enumerate(lines):
        if not line.startswith(_BULLETS) and len(line.split()) <= MAX_HEADING_WORDS and not line.endswith((",", ";")):
            found = _heading(line)
            if found is None and line.isupper() and i + 1 < len(lines) and lines[i + 1].isupper():
                found = _heading(f"{line} {lines[i + 1]}")  # "WHAT WE" / "EXPECT" on two lines
            section = found or section
        out.append(Line(section, line))
    return out


# ------------------------------------------------------------------ nice-to-have markers inside a sentence

_MARKER = re.compile(r"\bvyhodou\b|\bplusom\b|nice[- ]to[- ]have|\b(?:an? )?(?:strong |big |great |clear )?advantage\b|"
                     r"\ba (?:strong |big |great |huge )?plus\b|\((?:plus|bonus)\)|\bbonus points\b|\boptional\b|"
                     r"\b(?:is|are) preferred\b|\(preferred\)|\b(?:is|are) (?:beneficial|desirable|advantageous)\b|"
                     r"\bje vyhoda\b|\b(?:is|are) (?:welcome|strongly preferred|highly (?:valuable|advantageous))\b|"
                     r"\bnot (?:mandatory|a must)\b|\bvitan[ae]\b")
_CONJUNCTION = re.compile(r"\b(?:or|and|alebo|a|ci(?!/)|oder|und)\b")

_BEFORE_LEADING_MARKER = {"", "-", "it is", "it's", "its", "je", "velkou", "co je"}


def _segments(sentence: str) -> list[str]:
    return re.split(r",(?![^(]*\))", sentence)


def marked_nice(pattern: re.Pattern[str], line: str) -> bool:
    """Whether the line says that the skill matched by pattern is only an advantage.

    "Spring Boot, Apache Wicket (optional)" marks only Wicket; "RAP, SAP BTP or SAPUI5 is an advantage" marks all three.
    """
    for sentence in re.split(r"[;]|\.(?=\s|$)", fold(line)):
        if not pattern.search(plain(sentence)):
            continue
        marker = _MARKER.search(sentence)
        if marker is None:
            continue
        if sentence[:marker.start()].strip() in _BEFORE_LEADING_MARKER:
            return True  # "Výhodou je znalosť ...", "Nice to have: ..."
        segments = _segments(sentence)
        own = next(s for s in segments if _MARKER.search(s))
        if pattern.search(plain(own)):
            return True
        in_parentheses = re.search(rf"\([^)]*(?:{re.escape(marker.group())})[^)]*\)", sentence) is not None
        before = sentence[:sentence.index(own)]
        lead = own[:_MARKER.search(own).start()]
        # "A, B or C is an advantage", "A and B, with a basic understanding, is an advantage"
        whole_list = _CONJUNCTION.search(lead) or lead.strip() in ("", "is", "are", "je", "su")
        if not in_parentheses and whole_list and pattern.search(plain(before)):
            return True
    return False


# ------------------------------------------------------------------ communication skills

# The model rarely names them, or writes a whole sentence that is then left out as too long (gold: 26 of 27
# postings asking for them say so in one of these ways).
_COMMUNICATION = re.compile(
    r"komunikacn\w* (?:a \w+ )?(?:schopnost|zrucnost)|komunikativn|"
    r"communication\b[\w ,&/-]{0,60}?\bskills|communication (?:&|and) collaboration|skusenost\w* s komunikaciou|"
    r"(?:schopnost|vediet|viete|ability to|able to|confidence in) (?:\w+ ){0,2}(?:komunikova|communicat)|"
    r"communicat\w* (?:effectively|clearly)")
# A language level, not a soft skill: "Anglický jazyk na komunikatívnej úrovni", "komunikovať v angličtine"
_LANGUAGE_LEVEL = re.compile(r"komunikativn\w* (?:urovn|znalost)|komunikova\w* (?:v|po) (?:anglic|nemc|nemec|slovens)|"
                             r"communicat\w* in (?:english|german|slovak)")


def communication_requirement(lines: list[Line]) -> tuple[bool, str] | None:
    """(required, quote) when the requirements ask for communication skills; duties and benefits do not count."""
    hits = [line for line in lines if line.section in ("required", "nice", "other")
            and _COMMUNICATION.search(fold(line.text)) and not _LANGUAGE_LEVEL.search(fold(line.text))]
    if not hits:
        return None
    nice = [h for h in hits if h.section == "nice" or _MARKER.search(fold(h.text))]
    demanded = [h for h in hits if h not in nice]
    best = (demanded or nice)[0]
    return bool(demanded), excerpt(best.text, lambda text: _COMMUNICATION.search(fold(text)) is not None)


# ------------------------------------------------------------------ placing one skill

class Placement(NamedTuple):
    kind: str          # "required" | "nice" | "unknown" | "outside" | "missing"
    quote: str | None  # the page line that names the skill


def place_skill(pattern: re.Pattern[str], lines: list[Line]) -> Placement:
    """Finds the skill on the page. "outside": named only among duties, benefits or the company description."""
    hits = [line for line in lines if pattern.search(plain(line.text))]
    if not hits:
        return Placement("missing", None)

    def quote(line: Line) -> str:
        return excerpt(line.text, lambda text: pattern.search(plain(text)) is not None)

    in_lists = [h for h in hits if h.section in ("required", "nice")]
    if in_lists:
        optional = [h for h in in_lists if h.section == "nice" or marked_nice(pattern, h.text)]
        demanded = [h for h in in_lists if h not in optional]
        best = (demanded or optional)[0]
        return Placement("required" if demanded else "nice", quote(best))
    other = [h for h in hits if h.section == "other"]
    if other:
        optional = [h for h in other if marked_nice(pattern, h.text)]
        kind = "nice" if len(optional) == len(other) else "unknown"
        return Placement(kind, quote(other[0]))
    has_requirements = any(line.section == "required" for line in lines)
    optional = [h for h in hits if marked_nice(pattern, h.text)]
    if optional:  # a nice-to-have sentence is a requirement wherever it stands
        return Placement("nice", quote(optional[0]))
    return Placement("outside" if has_requirements else "unknown", quote(hits[0]))

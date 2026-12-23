import json
import re
from copy import deepcopy

from app.analytics_chat import MONTHLY_MINIMUM, ROLES, SENIORITIES
from app.analyst_query import (
    INTENTS, PROFILE_ROLE_PATTERNS, RANKING_TYPES, dictionary, target_mention,
)
from parser.normalize import CITIES, CITY_ABBREV
from parser.rules import fold


PREFIX = r"(?:a\s+(?:(?:[čc]o|iba|len|teraz)\s+)*|(?:iba|len)\s+)"
FOLLOWUP_START = re.compile(r"^(?:a\s+|iba\s+|len\s+|porovnaj\s+to\b)", re.IGNORECASE)
CITY_FORMS = {
    "Bratislava": "Bratislave", "Košice": "Košiciach", "Žilina": "Žiline",
    "Prešov": "Prešove", "Nitra": "Nitre", "Banská Bystrica": "Banskej Bystrici",
    "Trnava": "Trnave", "Trenčín": "Trenčíne", "Martin": "Martine", "Poprad": "Poprade",
    "Trebišov": "Trebišove", "Michalovce": "Michalovciach", "Zvolen": "Zvolene",
    "Piešťany": "Piešťanoch", "Prievidza": "Prievidzi", "Liptovský Mikuláš": "Liptovskom Mikuláši",
    "Ružomberok": "Ružomberku", "Spišská Nová Ves": "Spišskej Novej Vsi", "Humenné": "Humennom",
    "Komárno": "Komárne", "Nové Zámky": "Nových Zámkoch", "Levice": "Leviciach",
    "Lučenec": "Lučenci", "Revúca": "Revúcej", "Rimavská Sobota": "Rimavskej Sobote",
    "Považská Bystrica": "Považskej Bystrici", "Dubnica nad Váhom": "Dubnici nad Váhom",
    "Senica": "Senici", "Skalica": "Skalici",
}
CITY_LOOKUP = {fold(city): city for city in CITIES} | {
    fold(form): city for city, form in CITY_FORMS.items() if city in CITIES
} | CITY_ABBREV
SKILL_ENTITY_SCHEMA = {
    "type": "object", "required": ["name", "mention"], "additionalProperties": False,
    "properties": {"name": {"type": ["string", "null"], "maxLength": 120},
                   "mention": {"type": ["string", "null"], "maxLength": 120}},
}
SKILL_ENTITY_PROMPT = """Normalize exactly one IT skill name from the Slovak fragment.
Return its canonical name and copy the entire input as mention. Do not invent a different skill.
Javou -> {"name":"Java","mention":"Javou"}
Dockerom -> {"name":"Docker","mention":"Dockerom"}
For multiple skills or any extra condition return both fields null. Return JSON only."""


def valid_label(value: object) -> bool:
    return isinstance(value, str) and 0 < len(value.strip()) <= 120 and value.isprintable()


def valid_context(query: object) -> bool:
    if not isinstance(query, dict):
        return False
    intent = query.get("intent")
    if intent not in INTENTS or intent == "unsupported":
        return False
    required = {"intent", "scope", "target_skills", "filters"}
    if intent in ("top_skills", "skill_relationships"):
        required.add("ranking")
    if intent == "profile_comparison":
        required.add("target_roles")
    if query.keys() != required or query["scope"] not in ("dataset", "dashboard"):
        return False
    targets = query["target_skills"]
    if not isinstance(targets, list) or not all(valid_label(value) for value in targets):
        return False
    count = len(targets)
    if intent == "skill_relationships":
        if not 1 <= count <= 3:
            return False
    elif count != {"skill_demand": 1, "skill_comparison": 2}.get(intent, 0):
        return False
    if len({fold(value).strip() for value in targets}) != count:
        return False
    if "ranking" in query:
        ranking = query["ranking"]
        if (not isinstance(ranking, dict) or ranking.keys() != {"limit", "skill_type"}
                or type(ranking["limit"]) is not int or not 1 <= ranking["limit"] <= 50
                or ranking["skill_type"] not in RANKING_TYPES):
            return False
    if "target_roles" in query:
        roles = query["target_roles"]
        if (not isinstance(roles, list) or len(roles) != 2 or roles[0] == roles[1]
                or not all(isinstance(role, str) and role in PROFILE_ROLE_PATTERNS for role in roles)):
            return False
    filters = query["filters"]
    if not isinstance(filters, dict) or filters.keys() != {"role", "seniority", "city", "min_salary_eur_monthly", "skill_groups"}:
        return False
    if filters["role"] not in (None, *ROLES) or filters["seniority"] not in (None, *SENIORITIES):
        return False
    if intent == "profile_comparison" and filters["role"] is not None:
        return False
    if filters["city"] is not None and not valid_label(filters["city"]):
        return False
    minimum = filters["min_salary_eur_monthly"]
    if minimum is not None and (type(minimum) not in (int, float) or not 0 < minimum <= 1_000_000_000):
        return False
    groups = filters["skill_groups"]
    if not isinstance(groups, list) or len(groups) > 64:
        return False
    for group in groups:
        if not isinstance(group, dict) or group.keys() != {"include", "exclude"}:
            return False
        if not all(isinstance(values, list) and all(valid_label(value) for value in values) for values in group.values()):
            return False
        if not 1 <= len(group["include"]) + len(group["exclude"]) <= 8:
            return False
        if {fold(value) for value in group["include"] + group["exclude"]} & {fold(value) for value in targets}:
            return False
    return True


def followup_request(question: str) -> tuple[str, str | int | float | None] | None:
    text = question.strip().rstrip("?.! ").strip()
    compare = re.fullmatch(r"(?:a\s+)?porovnaj\s+to\s+(?:s|so)\s+(.+)", text, re.IGNORECASE)
    if compare:
        return "compare_skill", compare[1].strip()
    prefix = re.match(PREFIX, text, re.IGNORECASE)
    if not prefix:
        return ("unsupported", None) if FOLLOWUP_START.match(text) else None
    fragment = text[prefix.end():].strip()
    plain = fold(fragment)
    if plain in {"na slovensku", "na celom slovensku", "cele slovensko"}:
        return "country", None
    if plain in {"vo vsetkych mestach", "bez obmedzenia mesta", "vsetky mesta"}:
        return "city", None
    if plain in {"vsetky urovne", "pre vsetky urovne", "bez obmedzenia seniority"}:
        return "seniority", None
    if plain in {"bez mzdoveho filtra", "bez obmedzenia mzdy"}:
        return "min_salary_eur_monthly", None
    city = re.fullmatch(r"(?:v|vo)\s+(.+)", fragment, re.IGNORECASE)
    if city:
        name = CITY_LOOKUP.get(fold(city[1]).strip())
        return ("city", name) if name else ("unsupported", None)
    level = re.fullmatch(r"(?:pre\s+)?(junior|medior|senior|lead)(?:sk(?:a|e|y|u|ej|om|ym|ych|ymi)|a|i|ovi|ov|om|mi)?(?:\s+(?:pozicie|ponuky|miesta))?", plain)
    if level:
        return "seniority", level[1]
    pay = MONTHLY_MINIMUM.fullmatch(fragment)
    if pay:
        euros = int(re.sub(r"[.\s]", "", pay["euros"]))
        cents = int((pay["cents"] or "").ljust(2, "0"))
        minimum = euros + cents / 100
        return ("min_salary_eur_monthly", minimum) if 0 < minimum <= 1_000_000_000 else ("unsupported", None)
    return "unsupported", None


def normalize_followup_skill(fragment: str, complete) -> str | None:
    if not valid_label(fragment) or re.search(r"\b(?:a|aj|alebo|bez|v|vo|vs|versus|plus)\b|[,()]", fold(fragment)):
        return None
    data = json.loads(complete(fragment, SKILL_ENTITY_PROMPT, SKILL_ENTITY_SCHEMA))
    parsed = target_mention(data, fragment)
    if parsed is None or parsed[1].span() != (0, len(fragment)):
        return None
    name, _ = parsed
    original = fold(fragment)
    supplied = fold(data["name"].strip())
    aliases = [fragment]
    for suffix in ("om", "ou", "u", "e", "i", "a", "y"):
        if original.endswith(suffix) and len(fragment) > len(suffix) + 1:
            root = fragment[:-len(suffix)]
            aliases.extend([root, root + "a"])
    known = {target for alias in aliases if (entry := dictionary().lookup(alias)) and entry.action == "map"
             for target in entry.targets}
    if known:
        return name if name in known else None
    forms = {supplied, *(supplied + ending for ending in ("om", "ou", "u", "e", "i", "a", "y"))}
    if supplied.endswith("a"):
        forms.update(supplied[:-1] + ending for ending in ("ou", "e", "u", "y"))
    return name if original in forms else None


def resolve_followup(request: tuple[str, str | int | float | None], previous: object, complete) -> dict | None:
    if not valid_context(previous):
        return None
    operation, value = request
    if operation == "unsupported":
        return None
    query = deepcopy(previous)
    if operation == "country":
        query["scope"] = "dataset"
        query["filters"]["city"] = None
    elif operation == "compare_skill":
        if query["intent"] != "skill_demand" or not isinstance(value, str):
            return None
        skill = normalize_followup_skill(value, complete)
        if not skill or fold(skill) == fold(query["target_skills"][0]):
            return None
        query["intent"] = "skill_comparison"
        query["target_skills"].append(skill)
    else:
        query["filters"][operation] = value
    return query if valid_context(query) else None

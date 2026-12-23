import re
from collections import deque


AND = {"a", "aj", "i", "plus", "і", "й", "та"}
OR = {"alebo", "або"}
FILLER = {"s", "so", "na", "zároveň", "з", "із", "зі"}
SCOPED_WORD = re.compile(r"\b(?:alebo|або|bez)\b", re.IGNORECASE)
SKILL_SYNTAX = re.compile(r"[()]|\b(?:a|aj|i|plus|і|й|та|alebo|або|ale|bez)\b", re.IGNORECASE)
OPEN_GROUP = re.compile(r"(?:\(\s*(?:(?:s|so|na|з|із|зі)\s+)?)*(?:\bbez\s+)?$", re.IGNORECASE)
CLOSE_GROUP = re.compile(r"(?:\s*\))+")


def gap_tokens(gap: str, has_or: bool) -> list[str] | None:
    gap = re.sub(r"\bspolu\s+(?:s|so)\b", "a", gap, flags=re.IGNORECASE)
    words = [word for word in re.findall(r"\w+|[^\w\s]", gap.lower()) if word not in FILLER]
    tokens = []
    for index, word in enumerate(words):
        following = words[index + 1] if index + 1 < len(words) else None
        if word in AND:
            tokens.append("and")
        elif word in OR:
            tokens.append("or")
        elif word in ("(", ")"):
            tokens.append(word)
        elif word == "bez":
            tokens.append("without")
        elif (word == "ale" and following == "bez") or (word == "," and following in {"ale", "bez"}):
            continue
        elif word == "," and not has_or:
            tokens.append("and")
        else:
            return None
    return tokens


def build_skill_groups(question: str, skills: list[dict]) -> list[dict[str, list[str]]] | None:
    if not skills:
        return None if SCOPED_WORD.search(question) else []

    spans = []
    end = 0
    for skill in skills:
        if SKILL_SYNTAX.search(skill["mention"]):
            return None
        pattern = re.compile(rf"(?<!\w){re.escape(skill['mention'])}(?!\w)", re.IGNORECASE)
        match = pattern.search(question, end)
        if match is None:
            return None
        spans.append(match.span())
        end = match.end()

    before = question[:spans[0][0]]
    after = question[spans[-1][1]:]
    opening = OPEN_GROUP.search(before)
    closing = CLOSE_GROUP.match(after)
    if SCOPED_WORD.search(before[:opening.start()]) or SCOPED_WORD.search(after):
        return None
    starts_without = opening.group().rstrip().lower().endswith("bez")
    if starts_without and re.search(r"\b(?:ale|a|aj|i|plus|і|й|та)\s*$", before[:opening.start()], re.IGNORECASE):
        return None
    if re.match(r"\s+(?:a|aj|i|plus|і|й|та)\b", after[closing.end():] if closing else after, re.IGNORECASE):
        return None
    tokens = deque(["("] * opening.group().count("("))
    if starts_without:
        tokens.append("without")
    has_or = bool(re.search(r"\b(?:alebo|або)\b", question, re.IGNORECASE))
    for index, (skill, (_, end)) in enumerate(zip(skills, spans)):
        excluded = bool(tokens and tokens[-1] == "without")
        tokens.append((skill["name"],))
        if index + 1 == len(spans):
            break
        gap = gap_tokens(question[end:spans[index + 1][0]], has_or)
        if gap is None or (excluded and gap[:1] in (["and"], ["or"]) and "without" not in gap):
            return None
        tokens.extend(gap)
    tokens.extend([")"] * (closing.group().count(")") if closing else 0))

    def consume(token: str) -> bool:
        if tokens and tokens[0] == token:
            tokens.popleft()
            return True
        return False

    def atom() -> list[list[tuple[str, bool]]]:
        excluded = consume("without")
        if not excluded and consume("("):
            groups = alternatives()
            if not consume(")"):
                raise ValueError("Unclosed skill group")
            return groups
        if not tokens or not isinstance(tokens[0], tuple):
            raise ValueError("Expected a skill")
        skill, = tokens.popleft()
        return [[(skill, excluded)]]

    def conjunction() -> list[list[tuple[str, bool]]]:
        groups = atom()
        while consume("and") or (tokens and tokens[0] == "without"):
            right = atom()
            groups = [left + group for left in groups for group in right]
        return groups

    def alternatives() -> list[list[tuple[str, bool]]]:
        groups = conjunction()
        while consume("or"):
            groups.extend(conjunction())
        return groups

    try:
        groups = alternatives()
    except ValueError:
        return None
    if tokens:
        return None
    return [{"include": [skill for skill, excluded in group if not excluded],
             "exclude": [skill for skill, excluded in group if excluded]} for group in groups]

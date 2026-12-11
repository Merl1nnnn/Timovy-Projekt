import re
from collections import deque


AND = {"a", "aj", "i", "plus", "і", "й", "та"}
OR = {"alebo", "або"}
FILLER = {"s", "so", "na", "zároveň", "з", "із", "зі"}
OR_PATTERN = re.compile(r"\b(?:alebo|або)\b", re.IGNORECASE)
SKILL_SYNTAX = re.compile(r"[()]|\b(?:a|aj|i|plus|і|й|та|alebo|або)\b", re.IGNORECASE)
OPEN_GROUP = re.compile(r"(?:\(\s*(?:(?:s|so|na|з|із|зі)\s+)?)+$", re.IGNORECASE)
CLOSE_GROUP = re.compile(r"(?:\s*\))+")


def build_skill_groups(question: str, skills: list[dict]) -> list[list[str]] | None:
    if not skills:
        return None if OR_PATTERN.search(question) else []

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
    if OR_PATTERN.search(before) or OR_PATTERN.search(after):
        return None
    opening = OPEN_GROUP.search(before)
    closing = CLOSE_GROUP.match(after)
    if re.match(r"\s+(?:a|aj|i|plus|і|й|та)\b", after[closing.end():] if closing else after, re.IGNORECASE):
        return None
    tokens = deque(["("] * (opening.group().count("(") if opening else 0))
    has_or = OR_PATTERN.search(question)
    for index, (skill, (_, end)) in enumerate(zip(skills, spans)):
        tokens.append((skill["name"],))
        if index + 1 == len(spans):
            break
        gap = question[end:spans[index + 1][0]].lower()
        for token in re.findall(r"\w+|[^\w\s]", gap):
            if token in AND:
                tokens.append("and")
            elif token in OR:
                tokens.append("or")
            elif token in ("(", ")"):
                tokens.append(token)
            elif token == "," and not has_or:
                tokens.append("and")
            elif token not in FILLER:
                return None
    tokens.extend([")"] * (closing.group().count(")") if closing else 0))

    def consume(token: str) -> bool:
        if tokens and tokens[0] == token:
            tokens.popleft()
            return True
        return False

    def atom() -> list[list[str]]:
        if consume("("):
            groups = alternatives()
            if not consume(")"):
                raise ValueError("Unclosed skill group")
            return groups
        if not tokens or not isinstance(tokens[0], tuple):
            raise ValueError("Expected a skill")
        return [list(tokens.popleft())]

    def conjunction() -> list[list[str]]:
        groups = atom()
        while consume("and"):
            right = atom()
            groups = [left + group for left in groups for group in right]
        return groups

    def alternatives() -> list[list[str]]:
        groups = conjunction()
        while consume("or"):
            groups.extend(conjunction())
        return groups

    try:
        groups = alternatives()
    except ValueError:
        return None
    return None if tokens else groups

"""Skill dictionary: raw spelling -> canonical name(s), with type, parent and ESCO link.

skills/dictionary.csv has one row per spelling, so it can be edited in a spreadsheet:

    raw,canonical,action,type,parent,esco_uri,source,note
    Kubernetes,Kubernetes,map,technology,,,parser,      <- canonical row: raw == canonical, carries type/parent/esco_uri
    k8s,Kubernetes,map,,,,parser,                       <- alias row: points to a canonical row, nothing else
    JavaScript/TypeScript,JavaScript;TypeScript,split,,,,data,
    Doprava,,drop,,,,data,transport benefit, not a skill

Spellings are compared folded: case, diacritics, spaces and punctuation are ignored (".NET", "C#" and
"C++" keep their meaning). Changing this file never needs a re-parse: canonical names are rebuilt from
the raw names the parser stores (skills_raw).
"""

import csv
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

PATH = Path(__file__).with_name("dictionary.csv")
COLUMNS = ["raw", "canonical", "action", "type", "parent", "esco_uri", "source", "note"]
TYPES = ("technology", "method", "domain", "certification", "human_language", "soft_skill", "generic")
ACTIONS = ("map", "split", "drop")
_ESCO_URI = re.compile(r"^http://data\.europa\.eu/esco/skill/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def fold(name: str) -> str:
    """Comparison key: "Power automate", "Power-Automate" and "POWER AUTOMATE" are one spelling."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower().strip()
    lead_dot = s.startswith(".")
    s = re.sub(r"[^a-z0-9+#]", "", s)
    return "." + s if lead_dot and s else s


@dataclass(frozen=True)
class Skill:
    name: str
    type: str
    parent: str | None
    esco_uri: str | None


@dataclass(frozen=True)
class Entry:
    action: str               # map | split | drop
    targets: tuple[str, ...]  # canonical names (empty for drop)
    note: str
    raw: str = ""             # the spelling as written in the file


class Dictionary:
    def __init__(self, rows: list[dict[str, str]]) -> None:
        self.skills: dict[str, Skill] = {}
        self.entries: dict[str, Entry] = {}
        self.errors: list[str] = []
        self._build(rows)

    @classmethod
    def load(cls, path: Path = PATH, strict: bool = True) -> "Dictionary":
        with path.open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != COLUMNS:
                raise ValueError(f"{path.name}: columns must be {','.join(COLUMNS)}")
            dictionary = cls(list(reader))
        if strict and dictionary.errors:
            raise ValueError(f"{path.name}: {len(dictionary.errors)} errors:\n" + "\n".join(dictionary.errors[:20]))
        return dictionary

    def lookup(self, raw: str) -> Entry | None:
        return self.entries.get(fold(raw))

    def ancestors(self, name: str) -> list[str]:
        """Parent, grandparent, ...: "SAP S/4HANA" -> ["SAP"]."""
        out: list[str] = []
        skill = self.skills.get(name)
        while skill and skill.parent and skill.parent not in out:
            out.append(skill.parent)
            skill = self.skills.get(skill.parent)
        return out

    # ------------------------------------------------------------------ building and checking

    def _build(self, rows: list[dict[str, str]]) -> None:
        err = self.errors.append
        targets_of: list[tuple[int, str, tuple[str, ...]]] = []
        for line, row in enumerate(rows, start=2):  # line 1 is the header
            raw, canonical = row["raw"].strip(), row["canonical"].strip()
            action, kind = row["action"].strip(), row["type"].strip()
            parent, uri = row["parent"].strip(), row["esco_uri"].strip()
            key = fold(raw)
            if not key:
                err(f"line {line}: empty raw")
                continue
            if key in self.entries:
                err(f"line {line}: {raw!r} repeats an earlier spelling")
                continue
            if action not in ACTIONS:
                err(f"line {line}: action {action!r} is not one of {', '.join(ACTIONS)}")
                continue
            targets = tuple(t.strip() for t in canonical.split(";") if t.strip())
            if action == "drop" and targets:
                err(f"line {line}: drop row {raw!r} must have no canonical name")
            if action == "map" and len(targets) != 1:
                err(f"line {line}: map row {raw!r} needs exactly one canonical name")
            if action == "split" and len(targets) < 2:
                err(f"line {line}: split row {raw!r} needs two or more canonical names")
            is_canonical = action == "map" and raw == canonical
            if is_canonical:
                if kind not in TYPES:
                    err(f"line {line}: {raw!r} needs a type, one of {', '.join(TYPES)}")
                if uri and not _ESCO_URI.match(uri):
                    err(f"line {line}: {raw!r}: esco_uri {uri!r} is not an ESCO skill URI")
                self.skills[raw] = Skill(raw, kind, parent or None, uri or None)
            elif kind or parent or uri:
                err(f"line {line}: {raw!r} is an alias; type, parent and esco_uri belong on the row of {canonical!r}")
            self.entries[key] = Entry(action, targets, row.get("note", "").strip(), raw)
            targets_of.append((line, raw, targets))
        for line, raw, targets in targets_of:
            for target in targets:
                if target not in self.skills:
                    err(f"line {line}: {raw!r} points to {target!r}, which has no canonical row")
        for skill in self.skills.values():
            if skill.parent and skill.parent not in self.skills:
                err(f"{skill.name!r}: parent {skill.parent!r} has no canonical row")
            seen = {skill.name}
            current = skill
            while current.parent and current.parent in self.skills:
                if current.parent in seen:
                    err(f"{skill.name!r}: parent chain loops through {current.parent!r}")
                    break
                seen.add(current.parent)
                current = self.skills[current.parent]

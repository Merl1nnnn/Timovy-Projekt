"""Review of skill names the dictionary does not know yet: suggestions for a person, then their decisions.

1. suggest: every unknown name from the parsed postings, most frequent first, with a suggested decision:
   an alias of a known skill (the same name without a vendor, a close spelling), a new skill (with a parent
   when the name starts with a known skill, "SAP MM" -> SAP), or one new skill for several unknown spellings
   ("Hyper-V" and "Microsoft Hyper-V"). Nothing is decided: the decision column stays empty.
2. A person fills in the decision column of the rows they checked (alias, new, split, drop) and may correct
   canonical, type and parent. Rows without a decision are left for later.
3. apply: the decided rows are added to skills/dictionary.csv (source "review"). The whole dictionary is
   checked first; if anything is wrong, nothing is written and every error is listed with its line.

The file opens in Excel (UTF-8 with BOM); a file saved back with ";" as the separator is read as well.

Usage:
    uv run python -m skills.review suggest data/real/parsed/jobs.jsonl --out data/real/skills_review.csv
    uv run python -m skills.review apply data/real/skills_review.csv [--dry-run]
"""

import argparse
import csv
import difflib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from skills.canonicalize import canonical_skills
from skills.dictionary import COLUMNS, PATH, TYPES, Dictionary, fold

REVIEW_COLUMNS = ["raw", "postings", "quote", "decision", "canonical", "type", "parent", "note", "hint"]
DECISIONS = ("alias", "new", "split", "drop")
SOURCE = "review"
_VENDOR = re.compile(r"^(?:microsoft|ms|apache|oracle|google|amazon|ibm)\s+", re.IGNORECASE)
_VERSION = re.compile(r"\s+v?\d[\d.+/x]*$", re.IGNORECASE)  # ".NET 6/8", "Java 17+", "Angular v16"
# A known name followed by a word that adds nothing: "Virtualization technologies", "MQ systémov"
_FILLER = re.compile(r"\s+(?:tools?|technolog(?:y|ies)|systems?|platforms?|solutions?|skills?|knowledge|"
                     r"nástroj(?:e|ov)|systém(?:y|ov)|technológi(?:e|í)|postup(?:y|ov)|riešen(?:ia|í))$", re.IGNORECASE)
_ACRONYM = re.compile(r"(?<![A-Za-z0-9])[A-Z][A-Z0-9]+(?![A-Za-z0-9])")  # an acronym must match exactly: RNG is not RAG
MIN_FUZZY_LENGTH = 5  # "R" or "K6" are too short to be compared by spelling
FUZZY_CUTOFF = 0.88
SHORT_KEY = 10        # below this length one changed letter is a different name: OpenAPI is not OpenAI
SHORT_CUTOFF = 0.95


def _without_vendor(name: str) -> str:
    return _VENDOR.sub("", name).strip()


def _marks(key: str) -> tuple[str, str]:
    """What a spelling must keep to be the same name: C# is not C, Security+ is not Security, ES6 is not ES5."""
    return "".join(sorted(c for c in key if c in "+#")), "".join(c for c in key if c.isdigit())


class _Known:
    """The dictionary's spellings, for suggestions: folded spelling -> canonical name (map rows only)."""

    def __init__(self, dictionary: Dictionary) -> None:
        self.dictionary = dictionary
        self.by_fold = {key: e.targets[0] for key, e in dictionary.entries.items() if e.action == "map"}
        self.long_keys = [key for key in self.by_fold if len(key) >= MIN_FUZZY_LENGTH]
        # Longest names first, so "SAP S/4HANA ..." finds "SAP S/4HANA" before "SAP"
        self.prefixes = sorted(dictionary.skills, key=len, reverse=True)

    def alias_of(self, raw: str) -> tuple[str, str] | None:
        """A known skill this name most likely means, and why."""
        for stripped, what in ((_without_vendor(raw), "the vendor"), (_VERSION.sub("", raw), "the version"),
                               (_FILLER.sub("", raw), "the last word")):
            if stripped != raw and fold(stripped) in self.by_fold:
                return self.by_fold[fold(stripped)], f"the same as {self.by_fold[fold(stripped)]} without {what}"
        key = fold(raw)
        for plural in (key + "s", key[:-1] if key.endswith("s") else None):
            if plural and plural in self.by_fold:
                return self.by_fold[plural], f"singular/plural of {self.by_fold[plural]}"
        if len(key) < MIN_FUZZY_LENGTH:
            return None
        cutoff = SHORT_CUTOFF if len(key) < SHORT_KEY else FUZZY_CUTOFF
        acronyms = [a.lower() for a in _ACRONYM.findall(raw)]
        for close in difflib.get_close_matches(key, self.long_keys, n=3, cutoff=cutoff):
            spelling = self.dictionary.entries[close].raw
            if _marks(close) == _marks(key) and all(a in spelling.lower() for a in acronyms):
                score = difflib.SequenceMatcher(None, key, close).ratio()
                target = self.by_fold[close]
                where = "" if spelling == target else f", which means {target}"
                return target, f"spelled like {spelling} ({score:.2f}){where}"
        return None

    def split_of(self, raw: str) -> list[str] | None:
        """"Kubernetes/OpenShift" -> both names, when every part is known."""
        parts = [p.strip() for p in raw.split("/")]
        if len(parts) < 2 or not all(fold(p) in self.by_fold for p in parts):
            return None
        targets = list(dict.fromkeys(self.by_fold[fold(p)] for p in parts))
        return targets if len(targets) > 1 else None

    def parent_of(self, name: str) -> str | None:
        """A known technology the name starts with, as a whole word: "SAP MM" -> SAP, "AWS Bedrock" -> AWS.

        Only technologies: "IT recruitment" is not a kind of IT, "Sales Orders" not a kind of Sales."""
        for skill in self.prefixes:
            if (self.dictionary.skills[skill].type == "technology" and len(name) > len(skill)
                    and name.lower().startswith(skill.lower()) and name[len(skill)] in " -"):
                return skill
        return None


def unknown_names(records: list[dict[str, Any]], dictionary: Dictionary) -> list[dict[str, Any]]:
    """Unknown raw names: how many postings use each, and one quote."""
    postings: dict[str, int] = defaultdict(int)
    quote: dict[str, str] = {}
    for record in records:
        names = set()
        for s in canonical_skills(record, dictionary):
            if s["status"] == "unknown":
                names.add(s["raw"])
                quote.setdefault(s["raw"], s["quote"] or "")
        for name in names:
            postings[name] += 1
    return [{"raw": raw, "postings": n, "quote": quote[raw]} for raw, n in postings.items()]


def suggest(records: list[dict[str, Any]], dictionary: Dictionary) -> list[dict[str, Any]]:
    known = _Known(dictionary)
    names = unknown_names(records, dictionary)
    # Unknown spellings of one name ("Hyper-V", "Microsoft Hyper-V", "hyper v") form a group
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in names:
        groups[fold(_without_vendor(item["raw"]))].append(item)
    rows: list[dict[str, Any]] = []
    for members in sorted(groups.values(), key=lambda g: (-sum(m["postings"] for m in g),
                                                          min(m["raw"].casefold() for m in g))):
        members.sort(key=lambda m: (-m["postings"], len(m["raw"]), m["raw"].casefold()))
        head = members[0]["raw"]
        alias = known.alias_of(head)
        split = None if alias else known.split_of(head)
        for i, item in enumerate(members):
            row = {**item, "decision": "", "note": ""}
            if split:
                row |= {"canonical": ";".join(split), "type": "", "parent": "",
                        "hint": "split: every part is a known skill"}
            elif alias:
                target, why = alias
                row |= {"canonical": target, "type": "", "parent": "", "hint": f"alias: {why}"}
            elif i == 0:
                parent = known.parent_of(head)
                kind = dictionary.skills[parent].type if parent else ""
                row |= {"canonical": head, "type": kind, "parent": parent or "",
                        "hint": f"new: under {parent}" if parent else "new"}
                if len(members) > 1:
                    row["hint"] += f"; {len(members) - 1} more spelling(s) below"
            else:
                row |= {"canonical": head, "type": "", "parent": "", "hint": f"alias: another spelling of {head}"}
            rows.append(row)
    return rows


# ---------------------------------------------------------------------------------------------- apply


def read_review(path: Path, required: tuple[str, ...] = ("raw", "decision", "canonical", "type", "parent")
                ) -> list[dict[str, str]]:
    """A review file as saved by Excel or an editor: UTF-8 (BOM or not), "," or ";" as the separator."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError(f"{path.name}: not UTF-8; in Excel save it as 'CSV UTF-8'") from None
    header = text.split("\n", 1)[0]
    delimiter = ";" if header.count(";") > header.count(",") else ","
    reader = csv.DictReader(text.splitlines(), delimiter=delimiter)
    missing = set(required) - set(reader.fieldnames or [])
    if missing:
        raise ValueError(f"{path.name}: missing columns {', '.join(sorted(missing))}")
    return [{k: (v or "").strip() for k, v in row.items() if k} for row in reader]


def new_rows(review: list[dict[str, str]], dictionary: Dictionary) -> tuple[list[dict[str, str]], list[str], int]:
    """Dictionary rows for the decided review rows, the errors, and how many decided names were already there."""
    errors: list[str] = []
    rows: list[dict[str, str]] = []
    added: set[str] = set()  # folded spellings added by this file
    already = 0

    def add(raw: str, canonical: str, action: str, kind: str = "", parent: str = "", note: str = "") -> None:
        rows.append({"raw": raw, "canonical": canonical, "action": action, "type": kind, "parent": parent,
                     "esco_uri": "", "source": SOURCE, "note": note})
        added.add(fold(raw))

    # New skills first, so aliases further up the file may point to them
    decided = [(line, row) for line, row in enumerate(review, start=2) if row.get("decision")]
    decided.sort(key=lambda item: item[1]["decision"].lower() != "new")
    for line, row in decided:
        raw, decision = row["raw"], row["decision"].lower()
        canonical, kind, parent, note = row["canonical"], row["type"], row["parent"], row.get("note", "")
        where = f"line {line} ({raw!r})"
        if decision not in DECISIONS:
            errors.append(f"{where}: decision {row['decision']!r} is not one of {', '.join(DECISIONS)}")
            continue
        if dictionary.lookup(raw) is not None:
            already += 1  # applied before: running apply twice changes nothing
            continue
        if fold(raw) in added:
            if not (decision == "new" and canonical == raw):
                errors.append(f"{where}: this spelling is already decided earlier in the file")
            continue
        if decision == "drop":
            add(raw, "", "drop", note=note)
        elif decision == "split":
            add(raw, canonical, "split", note=note)  # targets are checked with the whole dictionary below
        elif decision == "alias":
            if not canonical:
                errors.append(f"{where}: alias needs the canonical name it points to")
                continue
            add(raw, canonical, "map", note=note)
        else:  # new
            name = canonical or raw
            if name in dictionary.skills:
                errors.append(f"{where}: {name!r} is already a skill in the dictionary; use alias")
                continue
            if kind not in TYPES:
                errors.append(f"{where}: a new skill needs a type, one of {', '.join(TYPES)}")
                continue
            if fold(name) not in added:
                add(name, name, "map", kind, parent, note)
            if name != raw:
                add(raw, name, "map")
    return rows, errors, already


def current_rows(path: Path = PATH) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def apply_review(review_path: Path, dictionary_path: Path = PATH, dry_run: bool = False) -> dict[str, Any]:
    existing = current_rows(dictionary_path)
    dictionary = Dictionary(existing)
    if dictionary.errors:
        raise ValueError(f"{dictionary_path.name} is already broken:\n" + "\n".join(dictionary.errors[:20]))
    rows, errors, already = new_rows(read_review(review_path), dictionary)
    if not errors:
        check = Dictionary(existing + rows)
        # Report the problem by review row, not by the dictionary's line number
        errors = [_review_line(message, len(existing)) for message in check.errors]
    if errors:
        raise ValueError(f"{review_path.name}: {len(errors)} errors, nothing written:\n" + "\n".join(errors))
    if rows and not dry_run:
        existing_text = dictionary_path.read_bytes()
        newline = "\r\n" if b"\r\n" in existing_text else "\n"  # a Windows checkout has CRLF lines
        with dictionary_path.open("a", encoding="utf-8", newline="") as f:
            if existing_text and not existing_text.endswith(b"\n"):
                f.write(newline)
            csv.DictWriter(f, fieldnames=COLUMNS, lineterminator=newline).writerows(rows)
    return {"added": len(rows), "already": already, "rows": rows}


def _review_line(message: str, existing: int) -> str:
    match = re.match(r"line (\d+): ", message)
    if match and int(match.group(1)) - 1 > existing:
        return "new dictionary row: " + message[match.end():]
    return message


def write_review(rows: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:  # the BOM tells Excel it is UTF-8
        writer = csv.DictWriter(f, fieldnames=REVIEW_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser(description="Перевірка невідомих назв навичок людиною.")
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("suggest", help="CSV невідомих назв із пропозиціями")
    s.add_argument("jobs", type=Path, help="jobs.jsonl з парсера")
    s.add_argument("--out", type=Path, required=True)
    a = sub.add_parser("apply", help="додати вирішені рядки до skills/dictionary.csv")
    a.add_argument("review", type=Path)
    a.add_argument("--dry-run", action="store_true", help="лише перевірити, нічого не записувати")
    args = ap.parse_args()
    if args.command == "suggest":
        if args.out.exists():
            raise SystemExit(f"{args.out} вже існує: рішення в ньому могли б загубитися. Вкажіть інший файл.")
        records = [json.loads(line) for line in args.jobs.read_text(encoding="utf-8").splitlines() if line.strip()]
        rows = suggest(records, Dictionary.load())
        write_review(rows, args.out)
        hints = defaultdict(int)
        for row in rows:
            hints[row["hint"].split(":")[0].split(";")[0]] += 1
        print(f"{len(rows)} невідомих назв -> {args.out} (" + ", ".join(f"{k} {v}" for k, v in hints.items()) + ")")
        return
    try:
        result = apply_review(args.review, dry_run=args.dry_run)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    verb = "Буде додано" if args.dry_run else "Додано"
    print(f"{verb} {result['added']} рядків до словника; вже були в ньому: {result['already']}.")


if __name__ == "__main__":
    main()

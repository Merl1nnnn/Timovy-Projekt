"""Raw skill names from the parser -> canonical names from skills/dictionary.csv.

Runs at export time, so a dictionary change never needs a re-parse. Only skills the parser kept (named on
the page, with a quote) are used; each keeps its raw spelling next to the canonical name:

    {"raw": "Powershell", "canonical": "PowerShell", "type": "technology", "parent": null, "esco_uri": null,
     "list": "required", "status": "known", "quote": "..."}

status: known (in the dictionary), unknown (not yet: the parser's name is kept, type is null),
dropped (the dictionary says it is not a skill; left out of the lists).

Usage (report of names the dictionary does not know yet, most frequent first):
    uv run python -m skills.canonicalize data/real/parsed/jobs.jsonl --unknown data/real/skills_unknown.csv
"""

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from skills.dictionary import Dictionary

_PARENTHESES = re.compile(r"\s*\(.*?\)\s*")
_VERSION = re.compile(r"\s+[\d.+]+$")  # "Java 17+"; "TYPO3" stays
_MARKER = re.compile(r"\s*[–-]\s*(a plus|nice to have|plus|bonus|výhodou)\s*$", re.IGNORECASE)


def _candidates(item: dict[str, Any]) -> list[str]:
    """Spellings to look up, most specific first: the raw name keeps "IEC 62443", which the parser cut to "IEC"."""
    raw = item["raw"]
    stripped = _VERSION.sub("", _PARENTHESES.sub(" ", _MARKER.sub("", raw)).strip()).strip()
    return [name for name in (raw, stripped, item.get("skill")) if name]


def _items(record: dict[str, Any]) -> list[dict[str, Any]]:
    """The parser's raw skills; records parsed before skills_raw existed fall back to their lists."""
    if isinstance(record.get("skills_raw"), list):
        return [i for i in record["skills_raw"] if i.get("status") == "kept"]
    quotes = record.get("skill_evidence") or {}
    return [{"raw": name, "skill": name, "list": listed, "quote": quotes.get(name), "source": "legacy"}
            for listed, key in (("required", "required_skills"), ("nice", "nice_to_have_skills"))
            for name in record.get(key) or []]


def canonical_skills(record: dict[str, Any], dictionary: Dictionary) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in _items(record):
        base = {"raw": item["raw"], "list": item.get("list") or "required", "quote": item.get("quote")}
        entry = next((e for e in map(dictionary.lookup, _candidates(item)) if e is not None), None)
        if entry is None:
            out.append(base | {"canonical": item.get("skill") or item["raw"], "type": None, "parent": None,
                               "esco_uri": None, "status": "unknown"})
        elif entry.action == "drop":
            out.append(base | {"canonical": None, "type": None, "parent": None, "esco_uri": None, "status": "dropped"})
        else:
            for name in entry.targets:  # a split ("JavaScript/TypeScript") shares the raw name and the quote
                skill = dictionary.skills[name]
                out.append(base | {"canonical": name, "type": skill.type, "parent": skill.parent,
                                   "esco_uri": skill.esco_uri, "status": "known"})
    return out


def apply(record: dict[str, Any], dictionary: Dictionary) -> dict[str, Any]:
    """A copy of the record with canonical lists and quotes, plus the per-skill detail in "skills"."""
    skills = canonical_skills(record, dictionary)
    required: list[str] = []
    nice: list[str] = []
    evidence: dict[str, str] = {}
    for s in skills:
        name = s["canonical"]
        if name is None:
            continue
        target = required if s["list"] == "required" else nice
        if name not in required and name not in target:
            target.append(name)
        if s["quote"] and name not in evidence:
            evidence[name] = s["quote"]
    nice = [n for n in nice if n not in required]  # one list per skill; required wins
    return record | {"required_skills": required, "nice_to_have_skills": nice,
                     "skill_evidence": {n: evidence[n] for n in required + nice if n in evidence}, "skills": skills}


def unknown_report(records: list[dict[str, Any]], dictionary: Dictionary) -> list[dict[str, Any]]:
    """Names the dictionary does not know, with how many postings use them and one quote."""
    count: Counter[str] = Counter()
    example: dict[str, str] = {}
    for record in records:
        names = set()
        for s in canonical_skills(record, dictionary):
            if s["status"] == "unknown":
                names.add(s["raw"])
                example.setdefault(s["raw"], s["quote"] or "")
        count.update(names)
    return [{"raw": raw, "postings": n, "quote": example[raw]} for raw, n in count.most_common()]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser(description="Канонізація навичок словником; звіт невідомих назв.")
    ap.add_argument("jobs", type=Path, help="jobs.jsonl з парсера")
    ap.add_argument("--unknown", type=Path, help="записати CSV невідомих назв")
    args = ap.parse_args()
    dictionary = Dictionary.load()
    records = [json.loads(line) for line in args.jobs.read_text(encoding="utf-8").splitlines() if line.strip()]
    statuses: Counter[str] = Counter()
    for record in records:
        statuses.update(s["status"] for s in canonical_skills(record, dictionary))
    total = sum(statuses.values())
    print(f"{len(records)} вакансій, {total} навичок: " +
          ", ".join(f"{k} {v} ({v / total:.0%})" for k, v in statuses.most_common()))
    if args.unknown:
        rows = unknown_report(records, dictionary)
        args.unknown.parent.mkdir(parents=True, exist_ok=True)
        with args.unknown.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["raw", "postings", "quote"])
            writer.writeheader()
            writer.writerows(rows)
        print(f"Невідомих назв: {len(rows)} -> {args.unknown}")


if __name__ == "__main__":
    main()

"""ESCO links for the most frequent skills: suggestions from the ESCO API, then a person's decisions.

ESCO (European Skills, Competences, Qualifications and Occupations) is the EU's multilingual skill
classification. Version v1.2.1 is used throughout, so a link never changes meaning under us.

1. suggest: for the N most frequent canonical skills without an ESCO link, the best ESCO skills by name,
   with English and Slovak labels and how well the name matches. API answers are cached, so a rerun is fast.
2. A person writes "yes" in the decision column to accept esco_uri (or pastes another ESCO skill URI
   there first), or "none" when ESCO has no such skill. Other rows are left for later.
3. apply: the accepted URIs go into the canonical rows of skills/dictionary.csv. The whole dictionary is
   checked first; if anything is wrong, nothing is written.

Usage:
    uv run python -m skills.esco suggest data/real/parsed/jobs.jsonl --top 100 --out data/real/esco_review.csv
    uv run python -m skills.esco apply data/real/esco_review.csv [--dry-run]
"""

import argparse
import csv
import json
import re
import sys
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from skills.canonicalize import canonical_skills
from skills.dictionary import COLUMNS, PATH, Dictionary, fold
from skills.review import read_review

API = "https://ec.europa.eu/esco/api"
VERSION = "v1.2.1"
CACHE = Path(__file__).resolve().parent.parent / "data" / "real" / "esco_cache.json"
REVIEW_COLUMNS = ["canonical", "type", "postings", "decision", "esco_uri", "label_en", "label_sk", "match", "others"]
SKIPPED_TYPES = {"generic"}  # "IT", "Data": no single ESCO skill
CANDIDATES = 3
_ESCO_SKILL = re.compile(r"^http://data\.europa\.eu/esco/skill/[0-9a-f-]{36}$")

Fetch = Callable[[str, dict[str, str]], dict[str, Any]]


class Esco:
    """The ESCO API with a file cache; fetch can be replaced in tests."""

    def __init__(self, fetch: Fetch | None = None, cache_path: Path | None = CACHE, pause: float = 0.2) -> None:
        self.cache_path = cache_path
        self.cache: dict[str, Any] = {}
        if cache_path and cache_path.exists():
            self.cache = json.loads(cache_path.read_text(encoding="utf-8"))
        self.fetch = fetch or self._http
        self.pause = pause

    def _http(self, path: str, params: dict[str, str]) -> dict[str, Any]:
        time.sleep(self.pause)  # a public service: one request at a time
        response = httpx.get(f"{API}/{path}", params=params, timeout=30)
        response.raise_for_status()
        return response.json()

    def _get(self, path: str, params: dict[str, str]) -> dict[str, Any]:
        key = path + "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
        if key not in self.cache:
            self.cache[key] = self.fetch(path, params | {"selectedVersion": VERSION})
        return self.cache[key]

    def save(self) -> None:
        if self.cache_path:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache_path.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")

    def search(self, name: str) -> list[str]:
        found = self._get("search", {"text": name, "type": "skill", "language": "en", "limit": str(CANDIDATES)})
        return [r["uri"] for r in found.get("_embedded", {}).get("results", [])]

    def skill(self, uri: str) -> dict[str, Any]:
        data = self._get("resource/skill", {"uri": uri, "language": "en"})
        labels = data.get("preferredLabel", {})
        alternatives = data.get("alternativeLabel", {})
        return {"uri": uri, "en": labels.get("en", ""), "sk": labels.get("sk", ""),
                "alt": alternatives.get("en", []) + alternatives.get("sk", [])}


def match(name: str, skill: dict[str, Any]) -> str:
    """exact: the preferred label is the name ("Python (computer programming)" counts); alternative: one of its
    other labels is; partial: ESCO only found it by its words."""
    key = fold(name)
    if key in (fold(skill["en"]), fold(re.sub(r"\s*\(.*?\)", "", skill["en"]))):
        return "exact"
    if any(fold(label) == key for label in skill["alt"]):
        return "alternative"
    return "partial"


def frequent_skills(records: list[dict[str, Any]], dictionary: Dictionary) -> Counter[str]:
    """Canonical skill -> how many postings name it."""
    count: Counter[str] = Counter()
    for record in records:
        count.update({s["canonical"] for s in canonical_skills(record, dictionary) if s["status"] == "known"})
    return count


def suggest(records: list[dict[str, Any]], dictionary: Dictionary, esco: Esco, top: int = 100) -> list[dict[str, Any]]:
    rows = []
    count = frequent_skills(records, dictionary)
    wanted = [(name, n) for name, n in sorted(count.items(), key=lambda item: (-item[1], item[0].casefold()))
              if dictionary.skills[name].type not in SKIPPED_TYPES and not dictionary.skills[name].esco_uri][:top]
    for name, postings in wanted:
        found = [esco.skill(uri) for uri in esco.search(name)]
        ranked = sorted(found, key=lambda s: ["exact", "alternative", "partial"].index(match(name, s)))
        best = ranked[0] if ranked else None
        kind = match(name, best) if best else "none found"
        rows.append({
            "canonical": name, "type": dictionary.skills[name].type, "postings": postings, "decision": "",
            # A partial match is only shown: someone has to choose it on purpose
            "esco_uri": best["uri"] if best and kind != "partial" else "",
            "label_en": best["en"] if best else "", "label_sk": best["sk"] if best else "", "match": kind,
            "others": " | ".join(f"{s['en']} <{s['uri']}>" for s in (ranked[1:] if kind != "partial" else ranked)),
        })
    esco.save()
    return rows


def write_review(rows: list[dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:  # the BOM tells Excel it is UTF-8
        writer = csv.DictWriter(f, fieldnames=REVIEW_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def apply_review(review_path: Path, dictionary_path: Path = PATH, dry_run: bool = False) -> dict[str, int]:
    review = read_review(review_path, required=("canonical", "decision", "esco_uri"))
    raw = dictionary_path.read_bytes().decode("utf-8")
    newline = "\r\n" if "\r\n" in raw else "\n"
    rows = list(csv.DictReader(raw.splitlines()))
    by_name = {row["raw"]: row for row in rows if row["action"] == "map" and row["raw"] == row["canonical"]}
    errors: list[str] = []
    linked = none = 0
    for line, row in enumerate(review, start=2):
        decision = row["decision"].lower()
        if not decision:
            continue
        where = f"line {line} ({row['canonical']!r})"
        target = by_name.get(row["canonical"])
        if target is None:
            errors.append(f"{where}: not a canonical skill of the dictionary")
        elif decision == "none":
            none += 1
        elif decision != "yes":
            errors.append(f"{where}: decision {row['decision']!r} is not yes or none")
        elif not _ESCO_SKILL.match(row["esco_uri"]):
            errors.append(f"{where}: {row['esco_uri']!r} is not an ESCO skill URI")
        elif target["esco_uri"] not in ("", row["esco_uri"]):
            errors.append(f"{where}: the dictionary already links {target['esco_uri']}")
        else:
            linked += target["esco_uri"] != row["esco_uri"]
            target["esco_uri"] = row["esco_uri"]
    errors += Dictionary(rows).errors
    if errors:
        raise ValueError(f"{review_path.name}: {len(errors)} errors, nothing written:\n" + "\n".join(errors))
    if linked and not dry_run:
        with dictionary_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator=newline)
            writer.writeheader()
            writer.writerows(rows)
    return {"linked": linked, "none": none}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser(description="Посилання ESCO для найчастіших навичок.")
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("suggest", help="CSV кандидатів ESCO для перевірки")
    s.add_argument("jobs", type=Path)
    s.add_argument("--top", type=int, default=100)
    s.add_argument("--out", type=Path, required=True)
    a = sub.add_parser("apply", help="записати прийняті esco_uri в skills/dictionary.csv")
    a.add_argument("review", type=Path)
    a.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if args.command == "suggest":
        if args.out.exists():
            raise SystemExit(f"{args.out} вже існує: рішення в ньому могли б загубитися. Вкажіть інший файл.")
        records = [json.loads(line) for line in args.jobs.read_text(encoding="utf-8").splitlines() if line.strip()]
        try:
            rows = suggest(records, Dictionary.load(), Esco(), args.top)
        except httpx.HTTPError as error:
            raise SystemExit(f"ESCO API недоступний: {error}") from None
        write_review(rows, args.out)
        kinds = Counter(row["match"] for row in rows)
        print(f"{len(rows)} навичок -> {args.out} (" + ", ".join(f"{k} {v}" for k, v in kinds.most_common()) + ")")
        return
    try:
        result = apply_review(args.review, dry_run=args.dry_run)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    verb = "Буде додано" if args.dry_run else "Додано"
    print(f"{verb} посилань ESCO: {result['linked']}; без відповідника в ESCO: {result['none']}.")


if __name__ == "__main__":
    main()

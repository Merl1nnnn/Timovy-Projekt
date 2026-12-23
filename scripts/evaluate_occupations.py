"""Compare a frozen SQLite snapshot with the current ranker on a fixed review set."""
import argparse
import csv
from collections import Counter
from pathlib import Path

from occupations.catalog import DEFAULT, digest, read_json
from occupations.ranking import annotate
from storage.snapshots import DEFAULT_DB, identity, load


def grade(choices, primary, alternatives):
    if not choices:
        return "missing"
    first = choices[0]["code"]
    if first == primary:
        return "exact"
    return "alternative" if first in alternatives else "different"


def compare(snapshot, reference, catalogue):
    """Use only the review keys for selection. Never pass labels into the ranker."""
    if reference["snapshot_id"] != snapshot["snapshot_id"]:
        raise ValueError("Snapshot ID mismatch")
    if reference["esco"] != catalogue["esco_version"] or snapshot["esco"]["fingerprint"] != digest(catalogue):
        raise ValueError("The catalogue must match the baseline")
    source = {identity(job): job for job in snapshot["jobs"]}
    keys = [identity(row) for row in reference["records"]]
    if not keys or len(set(keys)) != len(keys) or not set(keys).issubset(source):
        raise ValueError("Missing or repeated review keys")
    jobs = [source[key].copy() for key in keys]
    before = [job.pop("occupation_candidates") for job in jobs]
    current = annotate(jobs, catalogue)
    roles = {r["code"]: r["uri"] for r in catalogue["occupations"]}
    results = []
    for review, job, old in zip(reference["records"], jobs, before, strict=True):
        if review["title"] != job["title"]:
            raise ValueError("Review title differs from the snapshot")
        primary = review["primary"]
        code = primary["code"] if primary else None
        if code in roles and roles[code] != primary["uri"]:
            raise ValueError("Occupation URI mismatch")
        scope = "special" if not primary else "inside" if code in roles else "outside"
        alternatives = {r["code"] for r in review["alternatives"]}
        row = dict(site=job["site"], id=job["id"], title=job["title"], scope=scope,
                   primary=code, alternatives="|".join(sorted(alternatives)), confidence=review["confidence"])
        for prefix, choices in (("before", old), ("after", job["occupation_candidates"])):
            codes = [c["code"] for c in choices]
            row[prefix] = grade(choices, code, alternatives) if scope == "inside" else (
                "abstained" if not codes else "suggested")
            row[prefix + "_first"] = codes[0] if codes else None
            row[prefix + "_rank"] = codes.index(code) + 1 if code in codes else None
            row[prefix + "_leaders"] = "|".join(c["code"] for c in choices
                                                if choices[0]["score"] - c["score"] <= 0.0450001)
        results.append(row)
    return current, results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--occupations", type=Path, default=DEFAULT)
    parser.add_argument("--csv", type=Path, help="Optional new local file for per-posting comparisons")
    args = parser.parse_args()
    reference = read_json(args.reference)
    snapshot = load(args.db, sid=reference["snapshot_id"])
    current, rows = compare(snapshot, reference, read_json(args.occupations))
    print("Snapshot", snapshot["snapshot_id"], "review rows", len(rows))
    scoped = [row for row in rows if row["scope"] == "inside"]
    print("Scope", dict(Counter(row["scope"] for row in rows)))
    for prefix, version in (("before", snapshot["esco"]), ("after", current)):
        print(prefix, version["ranker"], "suggested", sum(bool(r[prefix + "_first"]) for r in rows),
              "inside", dict(Counter(r[prefix] for r in scoped)),
              "primary among candidates", sum(bool(r[prefix + "_rank"]) for r in scoped))
    print("Transitions within catalogue", dict(Counter((r["before"], r["after"]) for r in scoped)))
    if args.csv:
        with args.csv.open("x", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), delimiter=";")
            writer.writeheader()
            for row in rows:
                writer.writerow({k: "'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                                 else v for k, v in row.items()})


if __name__ == "__main__":
    main()

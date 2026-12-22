"""Import one local analytical sample. Reads jobs_real.json or the team's parser JSONL."""
import argparse
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from app.analyst_validation import validate_export
from occupations.catalog import DEFAULT, read_json
from occupations.ranking import annotate
from scripts.export_results import FIELDS, SKILL_DETAIL, export
from storage.snapshots import DEFAULT_DB, save, stamp, with_inventory

DEFAULT_INPUT = Path(__file__).resolve().parents[1] / "frontend/data/jobs_real.json"
PUBLIC = set(FIELDS) | {"published_at", "scraped_at", "salary_period", "company_headcount"}


def read_sample(source: Path, at: str | None = None) -> dict:
    if source.suffix.lower() == ".jsonl":
        # Reuse the team's dictionary, canonicalisation, public field list and redaction.
        with TemporaryDirectory() as folder:
            data = export(source, Path(folder) / "export.json", "real")
        times = [job.get("parsed_at") for job in data["jobs"]]
        if not at and not all(times):
            raise ValueError("Provide --at with a UTC offset when parsed_at is missing")
        data["generated_at"] = at or max(stamp(value) for value in times)
    else:
        if at:
            raise ValueError("--at is only for JSONL. The JSON export includes generated_at")
        data = json.loads(source.read_text(encoding="utf-8-sig"))
    if data.get("dataset_kind") != "real" or not isinstance(data.get("jobs"), list):
        raise ValueError("Expected the public real postings export")
    data = {key: data[key] for key in ("schema_version", "dataset_kind", "generated_at", "jobs") if key in data}
    for job in data["jobs"]:
        if set(job) - PUBLIC or any(set(skill) - set(SKILL_DETAIL) for skill in job.get("skills", [])):
            raise ValueError("Unexpected job fields. Supply the public export or use the parser JSONL")
        job["analyst_validation"] = validate_export(job)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--at", help="JSONL capture timestamp with timezone, defaults to latest parsed_at")
    parser.add_argument("--index", type=Path, help="Complete inventory index for the matching JSONL run; needs --at")
    parser.add_argument("--occupations", type=Path, help="Pinned catalogue. Defaults to the local download when present")
    args = parser.parse_args()
    if args.index and (not args.at or args.input.suffix.lower() != ".jsonl"):
        parser.error("--index requires the matching JSONL and explicit --at")
    data = read_sample(args.input, args.at)
    data["snapshot_kind"] = "sample"
    if args.index:
        data["jobs"] = with_inventory(data["jobs"], read_json(args.index), args.at)
        data["snapshot_kind"] = "inventory"
    if args.occupations or DEFAULT.exists():
        data["esco"] = annotate(data["jobs"], read_json(args.occupations or DEFAULT))
        print("ESCO", data["esco"]["version"], "suggestions for",
              sum(bool(j["occupation_candidates"]) for j in data["jobs"]), "postings")
    sid = save(data, args.db)
    counts = Counter(j["analyst_validation"]["status"] for j in data["jobs"])
    print(f"{sid} · {len(data['jobs'])} postings · {dict(counts)}")


if __name__ == "__main__":
    main()

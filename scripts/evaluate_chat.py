import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from app.analytics_chat import extract_filters
from app.analyst_query import QUERY_PROMPT, QUERY_SCHEMA
from parser.rules import fold


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "examples" / "chat-evaluation" / "fixture.json"
EMPTY_FILTERS = {"role": None, "seniority": None, "city": None, "min_salary_eur_monthly": None, "skill_groups": []}


def posting_ids(fixture: dict, queries: list) -> list:
    payload = {"jobs": fixture["jobs"], "rates": fixture["rates"], "queries": queries}
    result = subprocess.run(
        ["node", str(ROOT / "scripts" / "score_chat_results.cjs")],
        input=json.dumps(payload), text=True, capture_output=True, check=True, timeout=15,
    )
    return json.loads(result.stdout)


def normalized(filters: dict | None) -> dict | None:
    if filters is None:
        return None

    def label(value: str) -> str:
        return " ".join(value.split()).casefold()

    def group_keys(group: dict) -> tuple:
        return tuple(tuple(sorted({label(value) for value in group[mode]})) for mode in ("include", "exclude"))

    return {
        "role": label(filters["role"]) if filters["role"] else None,
        "seniority": label(filters["seniority"]) if filters["seniority"] else None,
        "city": " ".join(fold(filters["city"]).split()) if filters["city"] else None,
        "min_salary_eur_monthly": filters["min_salary_eur_monthly"],
        "skill_groups": sorted({group_keys(group) for group in filters["skill_groups"]}),
    }


def score(case: dict, actual: dict | None, ids: list | None, error: str | None) -> dict:
    expected = normalized(case["filters"])
    interpreted = normalized(actual)
    if expected is not None and interpreted is not None:
        mismatches = [field for field in EMPTY_FILTERS if expected[field] != interpreted[field]]
    else:
        mismatches = [] if expected == interpreted else ["supported"]
    return {
        "id": case["id"], "question": case["question"],
        "expected_filters": case["filters"], "actual_filters": actual,
        "expected_job_ids": case["job_ids"], "actual_job_ids": ids,
        "filters_correct": error is None and not mismatches,
        "result_correct": error is None and ids == case["job_ids"],
        "different_fields": mismatches, "error": error,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate SkillMiner chat on labelled Slovak questions")
    parser.add_argument("--fixture-only", action="store_true", help="Verify expected results without Ollama")
    parser.add_argument("--out", type=Path, help="Save a detailed JSON report")
    args = parser.parse_args()
    fixture_bytes = FIXTURE.read_bytes()
    fixture = json.loads(fixture_bytes)
    cases = fixture["cases"]
    for case in cases:
        if case["filters"] is not None:
            case["filters"] = EMPTY_FILTERS | case["filters"]
    supported = [case for case in cases if case["filters"] is not None]
    reference = posting_ids(fixture, [case["filters"] for case in cases])
    for case, ids in zip(cases, reference, strict=True):
        if ids != case["job_ids"]:
            print(f"{case['id']}: reference expected {case['job_ids']}, got {ids}", file=sys.stderr)
            return 1
    print(f"Dashboard filter with reference inputs: {len(supported)}/{len(supported)} exact posting lists", flush=True)
    if args.fixture_only:
        return 0

    from dotenv import load_dotenv

    load_dotenv()
    filters, errors = [], []
    for index, case in enumerate(cases, 1):
        print(f"[{index}/{len(cases)}] {case['id']}", file=sys.stderr, flush=True)
        try:
            actual, error = extract_filters(case["question"]), None
        except Exception as exc:
            actual, error = None, type(exc).__name__
        filters.append(actual)
        errors.append(error)

    outputs = posting_ids(fixture, filters)
    rows = [score(case, actual, ids, error) for case, actual, ids, error in zip(cases, filters, outputs, errors, strict=True)]
    supported_rows = [row for row in rows if row["expected_filters"] is not None]
    rejected_rows = [row for row in rows if row["expected_filters"] is None]
    metrics = {
        "supported_filters_exact": sum(row["filters_correct"] for row in supported_rows),
        "supported_results_exact": sum(row["result_correct"] for row in supported_rows),
        "correct_rejections": sum(row["result_correct"] for row in rejected_rows),
        "supported_count": len(supported_rows),
        "unsupported_count": len(rejected_rows),
        "errors": sum(error is not None for error in errors),
    }
    print(f"Exact filters: {metrics['supported_filters_exact']}/{metrics['supported_count']}")
    print(f"Exact posting lists: {metrics['supported_results_exact']}/{metrics['supported_count']}")
    print(f"Correctly refused: {metrics['correct_rejections']}/{metrics['unsupported_count']}")
    for row in rows:
        if not (row["filters_correct"] and row["result_correct"]):
            problem = row["error"] or ", ".join(row["different_fields"]) or "posting IDs"
            print(f"Mismatch in {row['id']}: {problem}")
    if args.out:
        report = {
            "model": os.getenv("OLLAMA_CHAT_MODEL", "qwen3:4b"),
            "fixture_sha256": hashlib.sha256(fixture_bytes).hexdigest(),
            "prompt_and_schema_sha256": hashlib.sha256(
                (QUERY_PROMPT + json.dumps(QUERY_SCHEMA, sort_keys=True)).encode()
            ).hexdigest(),
            "metrics": metrics,
            "cases": rows,
        }
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return int(bool(metrics["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())

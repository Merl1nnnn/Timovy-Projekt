import argparse
import json
import subprocess
from pathlib import Path
from unittest.mock import patch

from app.analyst_query import EMPTY, extract_query
from app.analyst_context import SKILL_ENTITY_SCHEMA
from scripts.evaluate_chat import EMPTY_FILTERS, normalized


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = [ROOT / "examples" / "chat-evaluation" / name for name in ("demand.json", "ranking.json", "salary.json", "skills.json", "profiles.json", "context.json")]


def expected_query(case: dict) -> dict | None:
    if "query" in case:
        query = case["query"]
        return None if query is None else query | {"filters": EMPTY_FILTERS | query.get("filters", {})}
    if case.get("target") is None and "ranking" not in case:
        return None
    reply = case["reply"]
    filters = EMPTY_FILTERS | {field: reply[field] for field in EMPTY_FILTERS if field in reply}
    if reply.get("skills"):
        filters["skill_groups"] = [{"include": [skill["name"] for skill in reply["skills"]], "exclude": []}]
    if "ranking" in case:
        return {"intent": "top_skills", "scope": case["scope"], "target_skills": [],
                "filters": filters, "ranking": case["ranking"]}
    return {"intent": "skill_demand", "scope": case["scope"], "target_skills": [case["target"]], "filters": filters}


def expected_result(case: dict) -> dict | None:
    if "expected" in case:
        return case["expected"]
    if "ranking" in case:
        return {**{field: case[field] for field in ("ranking", "scope", "sample", "ids", "rows", "coverage", "excluded")},
                "shares": [row[1] / case["sample"] for row in case["rows"]]}
    if case.get("target") is None:
        return None
    return {"target": case["target"], "scope": case["scope"], "sample": case["sample"], "ids": case["ids"],
            "count": len(case["ids"]), "share": len(case["ids"]) / case["sample"] if case["sample"] else None,
            "median": case["median"], "salary_count": case["salary_count"], "companies": case["companies"],
            "review_matches": case["review_matches"]}


def comparable_result(result: dict | None) -> dict | None:
    if result is None:
        return None
    if result["kind"] == "job_search":
        return {"kind": result["kind"], "ids": sorted(job["id"] for job in result["jobs"])}
    if result["kind"] == "skill_relationships":
        meta = result["metadata"]
        return {"kind": result["kind"], "scope": meta["scope"], "sample": meta["sampleCount"],
                "excluded": meta["excludedCount"], "targetExcluded": meta["targetExcluded"],
                "ids": sorted(job["id"] for job in result["jobs"]),
                **{field: result[field] for field in ("anchors", "ranking", "anchorCount", "coverage", "rows")}}
    if result["kind"] in ("skill_comparison", "profile_comparison"):
        meta = result["metadata"]
        return {"kind": result["kind"], "scope": meta["scope"], "sample": meta["sampleCount"],
                "excluded": meta["excludedCount"], "ids": sorted(job["id"] for job in result["jobs"]),
                "rows": result["rows"], "overlap": result["overlap"]}
    if result["kind"] == "salary_analytics":
        salary, meta = result["salary"], result["metadata"]
        return {"kind": result["kind"], "sample": meta["sampleCount"], "scope": meta["scope"],
                "excluded": meta["excludedCount"], "ids": sorted(job["id"] for job in result["jobs"]),
                "salary": None if salary is None else {field: salary[field] for field in
                    ("count", "mean", "median", "p25", "p75", "min", "max", "derivedCount", "excludedCount")}}
    if result["kind"] == "top_skills":
        meta, rows = result["metadata"], result["rows"]
        return {"ranking": result["ranking"], "scope": meta["scope"], "sample": meta["sampleCount"],
                "ids": sorted(job["id"] for job in result["jobs"]), "coverage": result["coverage"],
                "excluded": meta["excludedCount"],
                "rows": [[row[k] for k in ("name", "count", "required", "nice")] for row in rows],
                "shares": [row["share"] for row in rows]}
    if result["kind"] != "skill_demand":
        return {"kind": result["kind"]}
    meta, kpis = result["metadata"], result["kpis"]
    return {"target": result["target"], "scope": meta["scope"], "sample": meta["sampleCount"],
            "ids": sorted(job["id"] for job in result["jobs"]), "count": kpis["count"], "share": kpis["share"],
            "median": kpis["median"], "salary_count": kpis["salaryCount"], "companies": kpis["companies"],
            "review_matches": meta["targetExcluded"]}


def comparable_query(query: dict | None) -> dict | None:
    return None if query is None else query | {"filters": normalized(query["filters"])}


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate analyst queries and analytics on reference fixtures")
    parser.add_argument("--live", action="store_true", help="Call the configured Ollama model instead of reference replies")
    parser.add_argument("--out", type=Path, help="Write the per-question JSON report")
    parser.add_argument("--mock-preview", action="store_true", help="Serve a local UI preview using only fixture replies")
    args = parser.parse_args()
    fixtures = [json.loads(path.read_text(encoding="utf-8")) for path in FIXTURES]
    cases_all = [case for fixture in fixtures for case in [*fixture["cases"], *fixture["unsupported_cases"]]]
    replies = {case["question"]: EMPTY | case["reply"] for case in cases_all if "reply" in case}
    entity_replies = {case["entity_fragment"]: case["entity_reply"] for case in cases_all if "entity_fragment" in case}
    replies["Koľko backendových ponúk spomína Python aj Docker?"] = EMPTY | {
        "role": "Backend", "skills": [{"name": name, "mention": name} for name in ("Python", "Docker")]
    }

    def fake(question, prompt, schema):
        if schema == SKILL_ENTITY_SCHEMA:
            return json.dumps(entity_replies.get(question, {"name": None, "mention": None}))
        return json.dumps(replies.get(question, EMPTY | {"supported": False, "intent": "unsupported"}))

    if args.mock_preview:
        if args.live:
            parser.error("Choose either --live or --mock-preview")
        from app.dashboard import serve
        with patch("app.analyst_query.complete_question", fake):
            print("Mock preview: fixture replies only, Ollama is not used.", flush=True)
            serve(8790, 300, demo=True, open_browser=False)
        return 0

    rows = []
    for fixture in fixtures:
        cases = [*fixture["cases"], *fixture["unsupported_cases"]]
        queries, errors = [], []
        previous, active_conversation = None, None
        for case in cases:
            conversation = case.get("conversation")
            if conversation is None or conversation != active_conversation:
                previous = None
            active_conversation = conversation
            try:
                if args.live:
                    query = extract_query(case["question"], previous)
                else:
                    with patch("app.analyst_query.complete_question", fake):
                        query = extract_query(case["question"], previous)
                queries.append(query)
                errors.append(None)
                previous = query if conversation else None
            except Exception as exc:
                queries.append(None)
                errors.append(type(exc).__name__)
                previous = None
        output = subprocess.run(["node", str(ROOT / "scripts" / "score_analyst_results.cjs")],
                                input=json.dumps({"fixture": fixture, "queries": queries}), text=True,
                                capture_output=True, check=True, timeout=15)
        for case, query, result, error in zip(cases, queries, json.loads(output.stdout), errors, strict=True):
            reference = expected_query(case)
            intent_ok = error is None and (query or {}).get("intent") == (reference or {}).get("intent")
            filters_ok = error is None and comparable_query(query) == comparable_query(reference)
            result_ok = error is None and comparable_result(result) == expected_result(case)
            rows.append({"id": case["id"], "question": case["question"], "intent_correct": intent_ok,
                         "query_correct": filters_ok, "result_correct": result_ok, "error": error,
                         "expected_query": reference, "actual_query": query, "expected_result": expected_result(case),
                         "actual_result": comparable_result(result)})
    metrics = {field: sum(row[field] for row in rows) for field in ("intent_correct", "query_correct", "result_correct")}
    mode = "live" if args.live else "mock"
    print(f"{mode} evaluation ({len(rows)} questions)")
    for field, count in metrics.items():
        print(f"{field}: {count}/{len(rows)}")
    for row in rows:
        if not all(row[field] for field in metrics):
            print(f"Mismatch: {row['id']}")
    if args.out:
        args.out.write_text(json.dumps({"mode": mode, "metrics": metrics, "cases": rows}, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
    return int(any(not all(row[field] for field in metrics) for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())

"""Consistency checks on exported fields. Never change parser decisions or infer missing values."""


def validate_export(job: dict, *, source_text: str | None = None, evidence_client=None) -> dict:
    if (source_text is None) != (evidence_client is None):
        raise ValueError("Provide both a posting and an evidence client for a second pass")
    issues = []
    missing = []
    if not isinstance(job.get("title"), str) or not job["title"].strip():
        issues.append("missing_title")
    if type(job.get("low_confidence")) is not bool:
        issues.append("missing_parser_flag")
    confidence = job.get("confidence")
    if type(confidence) not in (int, float) or not 0 <= confidence <= 1:
        issues.append("invalid_parser_confidence")
    if job.get("seniority_source") == "experience" and job.get("min_experience_years") is None:
        issues.append("missing_experience")
    if bool(job.get("seniority")) != bool(job.get("seniority_source")):
        issues.append("incomplete_seniority")
    low, high = job.get("salary_min"), job.get("salary_max")
    amounts = [v for v in (low, high) if v is not None]
    if any(type(v) not in (int, float) or v < 0 for v in amounts):
        issues.append("invalid_salary")
    elif len(amounts) == 2 and low > high:
        issues.append("reversed_salary")
    if amounts and not job.get("salary_currency"):
        issues.append("missing_currency")
    if amounts and not job.get("salary_period"):
        missing.append("salary_period")
    required = set(job.get("required_skills") or [])
    nice = set(job.get("nice_to_have_skills") or [])
    if required & nice:
        issues.append("conflicting_skill_lists")
    evidence = job.get("skill_evidence") or {}
    unsupported = sorted(name for name in required | nice if not (evidence.get(name) or "").strip())
    if unsupported:
        issues.append("missing_quote")
    result = {"version": "export-fields-v1", "status": "review" if issues else "consistent",
              "issues": issues, "missing_fields": missing, "skills_without_quotes": unsupported}
    if evidence_client is not None:
        from app.evidence_validator import validate_record

        result["evidence"] = validate_record(evidence_client, job, source_text)
        if result["evidence"]["review_required"]:
            result["status"] = "review"
    return result

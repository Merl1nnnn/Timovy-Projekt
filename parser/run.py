"""Parses all raw pages from data/raw/ with the LLM -> data/parsed/jobs.jsonl.

A rerun skips pages whose text has not changed (an Ollama run is slow); --force parses the selection again.
Usage: uv run python -m parser.run [--site profesia|linkedin] [--limit N] [--force]
       uv run python -m parser.run --real   # real postings: data/real/raw -> data/real/parsed, no publishing
       uv run python -m parser.run --collected --limit 50   # the next 50 postings of the collection server
"""

import argparse
from hashlib import sha256
import json
import os
import sys
from tempfile import NamedTemporaryFile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from parser.extract import ExtractionError, extract
from parser.html_text import html_to_text, page_title
from parser.llm import LLMClient, LLMError, make_client
from parser.quality import check
from scripts.publish_results import publish

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PARSED_DIR = ROOT / "data" / "parsed"
REAL_RAW_DIR = ROOT / "data" / "real" / "raw"
REAL_PARSED_DIR = ROOT / "data" / "real" / "parsed"
# The collection server's archive is unpacked next to data/real/raw, whose postings belong to the gold set.
COLLECTED_RAW_DIR = ROOT / "data" / "real" / "server_raw" / "raw"
COLLECTED_PARSED_DIR = ROOT / "data" / "real" / "server_parsed"


def load_index(raw_dir: Path, site: str | None = None) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for index_file in sorted(raw_dir.glob("*/index.json")):
        if site and index_file.parent.name != site:
            continue
        entries += json.loads(index_file.read_text(encoding="utf-8"))
    return entries


def batch_order(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Postings still online first, newest first, so every batch adds the most useful ones."""
    newest = sorted(entries, key=lambda e: e.get("first_seen") or e.get("scraped_at") or "", reverse=True)
    return sorted(newest, key=lambda e: bool(e.get("removed_at")))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def parse_entry(client: LLMClient, entry: dict[str, Any], text: str, title: str | None = None) -> dict[str, Any]:
    started = time.perf_counter()
    posting, attempts = extract(client, text, source_url=entry["url"], page_title=title)
    report = check(posting, text)
    return {
        "site": entry["site"],
        "id": entry["id"],
        **posting.model_dump(),
        "confidence": report.confidence,
        "low_confidence": report.low_confidence,
        "quality_issues": report.issues,
        "attempts": attempts,
        "model": client.name,
        "elapsed_s": round(time.perf_counter() - started, 1),
        "parsed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def save_jobs(path: Path, records: dict[str, dict[str, Any]]) -> None:
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            for record in records.values():
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def run(client: LLMClient, raw_dir: Path = RAW_DIR, out_dir: Path = PARSED_DIR, site: str | None = None,
        limit: int | None = None, force: bool = False, newest_first: bool = False,
        known: dict[str, str] | None = None) -> tuple[int, int]:
    """Returns (succeeded, failed) for this run. known: url -> text hash of postings parsed elsewhere, to skip."""
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs_path, errors_path = out_dir / "jobs.jsonl", out_dir / "errors.jsonl"
    records = {r["source_url"]: r for r in read_jsonl(jobs_path)}
    entries = load_index(raw_dir, site)
    if newest_first:
        entries = batch_order(entries)
    print(f"{client.name}: перевіряємо {len(entries)} сторінок (уже є {len(records)})")
    ok = failed = 0
    for i, entry in enumerate(entries, start=1):
        if limit is not None and ok + failed >= limit:
            break
        html = (raw_dir / entry["file"]).read_text(encoding="utf-8")
        content = html_to_text(html)
        digest = sha256(content.encode("utf-8")).hexdigest()
        existing = records.get(entry["url"])
        if not force and existing and "text_hash" not in existing:
            # Parsed before text hashes existed: adopt the current hash instead of an hour-long re-parse.
            existing["text_hash"] = digest
            save_jobs(jobs_path, records)
            continue
        if not force and existing and existing.get("text_hash") == digest:
            continue
        if not force and known and known.get(entry["url"]) == digest:
            continue
        try:
            record = parse_entry(client, entry, content, page_title(html))
        except (ExtractionError, LLMError) as e:
            failed += 1
            with errors_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"url": entry["url"], "error": str(e)[:2000],
                                    "last_output": getattr(e, "last_output", "")[:2000]}, ensure_ascii=False) + "\n")
            print(f"[{i}/{len(entries)}] ПОМИЛКА {entry['url']}: {str(e)[:150]}")
            continue
        ok += 1
        record["text_hash"] = digest
        record["scraped_at"] = entry.get("scraped_at")
        records[entry["url"]] = record
        save_jobs(jobs_path, records)  # rewritten after every page: an interrupted run keeps its work
        flag = " LOW" if record["low_confidence"] else ""
        print(f"[{i}/{len(entries)}] {record['elapsed_s']:>5}s conf={record['confidence']:.2f}{flag}  {record['title']}")
    return ok, failed


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser(description="LLM-парсер сирих сторінок вакансій.")
    ap.add_argument("--site", choices=["profesia", "linkedin"])
    ap.add_argument("--limit", type=int, help="обробити не більше N сторінок")
    ap.add_argument("--force", action="store_true", help="повторно розпарсити вибрані сторінки")
    ap.add_argument("--no-publish", action="store_true", help="лише локальна обробка без публікації")
    ap.add_argument("--real", action="store_true",
                    help="реальні вакансії (data/real/); результати НЕ публікуються автоматично")
    ap.add_argument("--collected", action="store_true",
                    help="вакансії з сервера збору (data/real/server_raw/raw), найновіші спершу; НЕ публікуються автоматично")
    args = ap.parse_args()
    raw_dir, parsed_dir = (REAL_RAW_DIR, REAL_PARSED_DIR) if args.real else (RAW_DIR, PARSED_DIR)
    batch: dict[str, Any] = {}
    if args.collected:
        raw_dir, parsed_dir = COLLECTED_RAW_DIR, COLLECTED_PARSED_DIR
        if not any(raw_dir.glob("*/index.json")):
            raise SystemExit(f"Немає даних у {raw_dir}. Спершу завантажте й розпакуйте архів із сервера (README).")
        batch = {"newest_first": True, "known": {r["source_url"]: r["text_hash"]
                 for r in read_jsonl(REAL_PARSED_DIR / "jobs.jsonl") if r.get("text_hash")}}
    try:
        ok, failed = run(make_client(), raw_dir=raw_dir, out_dir=parsed_dir, site=args.site,
                         limit=args.limit, force=args.force, **batch)
    except httpx.ConnectError as e:
        raise SystemExit(f"LLM недоступна ({e}). Чи запущено Ollama (ollama serve)?")
    print(f"Готово: {ok} успішно, {failed} з помилками -> {parsed_dir}")
    if args.real or args.collected:
        # Real data is never mixed with synthetic data or published without a manual review
        # (site permission, personal data). Publish manually: scripts/publish_results.py --kind real.
        print("Реальні дані не публікуються автоматично.")
        return
    enabled = os.getenv("AUTO_PUBLISH", "true").lower() not in {"0", "false", "no"}
    if not args.no_publish and enabled and (PARSED_DIR / "jobs.jsonl").exists():
        try:
            result = publish(PARSED_DIR / "jobs.jsonl", kind=os.getenv("DATASET_KIND", "synthetic"))
        except (RuntimeError, OSError, ValueError) as error:
            raise SystemExit(f"Публікація не вдалася: {error}. Локальні дані збережено; повторіть запуск.") from None
        if result["changed"]:
            print(f"Результати відправлено: {result['url']}. GitHub Pages оновиться після deployment.")
        else:
            print("На сайті вже актуальні результати; повторна публікація не потрібна.")


if __name__ == "__main__":
    main()

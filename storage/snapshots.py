"""Local versioned read model. Only sanitized dashboard snapshots belong here."""
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data/db/skillminer.sqlite3"
DDL = """
CREATE TABLE IF NOT EXISTS snapshots (
    id TEXT PRIMARY KEY, observed_at TEXT NOT NULL, metadata TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('sample', 'inventory'))
);
CREATE TABLE IF NOT EXISTS versions (
    hash TEXT PRIMARY KEY, payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS observations (
    snapshot_id TEXT NOT NULL REFERENCES snapshots(id),
    site TEXT NOT NULL, external_id TEXT NOT NULL,
    version_hash TEXT NOT NULL REFERENCES versions(hash),
    PRIMARY KEY (snapshot_id, site, external_id)
);
CREATE INDEX IF NOT EXISTS observed ON snapshots(observed_at);
CREATE INDEX IF NOT EXISTS post_history ON observations(site, external_id);
"""


def stamp(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Snapshot requires an explicit timezone")
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))


def hash_text(value):
    return hashlib.sha256(value.encode()).hexdigest()


def identity(row):
    if not row.get("site") or not row.get("id"):
        raise ValueError("Missing site or posting id")
    return str(row["site"]), str(row["id"])


def with_inventory(jobs, index, at):
    """Use a complete collector index, including withdrawals without changed HTML."""
    if not index:
        raise ValueError("Expected complete non-empty collector index")
    parsed = {identity(job): job for job in jobs}
    if len(parsed) != len(jobs):
        raise ValueError("Duplicate posting in parsed data")
    seen, active = set(), []
    for entry in index:
        key = identity(entry)
        if key in seen:
            raise ValueError("Duplicate collector id")
        seen.add(key)
        for field in ("first_seen", "last_seen", "scraped_at", "updated_at", "removed_at"):
            if entry.get(field) and stamp(entry[field]) > stamp(at):
                raise ValueError(f"{key} contains events after snapshot time")
        if "removed_at" not in entry or not entry.get("first_seen") or not entry.get("last_seen"):
            raise ValueError("Collector lifecycle fields missing")
        if entry["removed_at"]:
            continue
        row = parsed.get(key)
        if not row or not row.get("scraped_at") or stamp(row["scraped_at"]) != stamp(entry["scraped_at"]):
            raise ValueError(f"Missing or stale parsed version for {key}")
        active.append(row | {field: entry.get(field) for field in
                            ("first_seen", "last_seen", "updated_at", "removed_at")})
    return active


def save(snapshot, path=DEFAULT_DB):
    if snapshot.get("dataset_kind") != "real" or not isinstance(snapshot.get("jobs"), list):
        raise ValueError("Expected a real dashboard snapshot")
    kind = snapshot.get("snapshot_kind", "sample")
    observed = stamp(snapshot["generated_at"])
    metadata = encode({k: v for k, v in snapshot.items() if k not in ("jobs", "snapshot_history", "snapshot_id")})
    versions = {}
    entries = []
    for job in snapshot["jobs"]:
        site, external = identity(job)
        payload = encode(job)
        version = hash_text(payload)
        versions[version] = payload
        entries.append((site, external, version))
    if len({item[:2] for item in entries}) != len(entries):
        raise ValueError("Duplicate posting in snapshot")
    sid = hash_text(encode([metadata, sorted(entries)]))
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(DDL)
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM snapshots WHERE id=?", (sid,)).fetchone():
            return sid
        db.execute("INSERT INTO snapshots VALUES(?,?,?,?)", (sid, observed, metadata, kind))
        db.executemany("INSERT OR IGNORE INTO versions VALUES(?,?)", versions.items())
        db.executemany("INSERT INTO observations VALUES(?,?,?,?)", [(sid, *row) for row in entries])
    return sid


def load(path=DEFAULT_DB, sid=None, *, history=False):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        if sid is None:
            current = db.execute("SELECT * FROM snapshots ORDER BY observed_at DESC, rowid DESC LIMIT 1").fetchone()
        else:
            current = db.execute("SELECT * FROM snapshots WHERE id=?", (sid,)).fetchone()
        if not current:
            raise LookupError("Unknown snapshot")

        def unpack(row):
            payloads = db.execute("""SELECT payload FROM observations JOIN versions ON version_hash=hash
                                     WHERE snapshot_id=? ORDER BY observations.rowid""", (row["id"],))
            return json.loads(row["metadata"]) | {"snapshot_id": row["id"],
                                                 "jobs": [json.loads(p[0]) for p in payloads]}

        data = unpack(current)
        if history and current["kind"] == "inventory":
            rows = db.execute("""SELECT * FROM snapshots WHERE rowid IN
                (SELECT max(rowid) FROM snapshots WHERE kind='inventory' AND observed_at < ? GROUP BY observed_at)
                ORDER BY observed_at DESC LIMIT 30""", (current["observed_at"],))
            data["snapshot_history"] = [unpack(r) for r in rows][::-1]
        return data


def history(path=DEFAULT_DB):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute("""
            SELECT id, observed_at, kind,
                   (SELECT count(*) FROM observations WHERE snapshot_id = snapshots.id) AS postings
            FROM snapshots ORDER BY observed_at DESC, rowid DESC
        """)]

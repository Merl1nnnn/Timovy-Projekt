"""Verify that the local API and the published dashboard keep separate data sources."""
import subprocess
import sys
from pathlib import Path

import httpx

from storage.snapshots import save


def test_local_snapshot_does_not_replace_published_files(tmp_path):
    root = Path(__file__).resolve().parents[1]
    db = tmp_path / "sample.sqlite3"
    jobs = [{"site": "test", "id": "1", "title": "Local job"}]
    sid = save({"dataset_kind": "real", "generated_at": "2026-11-15T10:00:00Z", "jobs": jobs}, db)
    command = [sys.executable, "-m", "app.dashboard", "--port", "0", "--no-open", "--real", "--db", str(db)]
    with subprocess.Popen(command, cwd=root, stdout=subprocess.PIPE, text=True) as server:
        try:
            url = server.stdout.readline().strip().removeprefix("SkillMiner: ")
            assert url.endswith("/?data=real#/analytics")
            origin = url.split("/?", 1)[0]
            with httpx.Client(base_url=origin, trust_env=False) as client:
                assert client.get("/").content == (root / "frontend/index.html").read_bytes()
                assert client.get("/api/v1/snapshots").json()["snapshots"][0]["id"] == sid
                assert client.get("/api/v1/postings", params={"snapshot": sid}).json()["jobs"] == jobs
                assert client.get("/api/v1/postings?snapshot=unknown").status_code == 404
                assert client.post("/api/analytics-chat", headers={"Origin": origin}, json={}).status_code == 400
                export = root / "frontend/data/jobs_real.json"
                if export.is_file():
                    assert client.get("/data/jobs_real.json").content == export.read_bytes()
        finally:
            server.terminate()

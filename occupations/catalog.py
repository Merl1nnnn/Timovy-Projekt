"""Pin the occupation catalogue to the same ESCO release as the skill index."""
import argparse
import hashlib
import json
import re
import time
from pathlib import Path

import httpx

from skills.esco import VERSION


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False)


def digest(value):
    content = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


API = "https://ec.europa.eu/esco/api/resource/occupation"
DEFAULT = Path("data/esco") / VERSION / "occupations.json"


def extract_page(page):
    rows = []
    for item in page["concepts"]:
        uri = item["uri"]
        node = page["_embedded"][uri]
        if node["uri"] != uri or node["className"] != "Occupation":
            raise ValueError("Invalid ESCO occupation")
        if "/occupation/" not in uri:
            continue
        code = node.get("code", "")
        if not re.match(r"^(?:25\d\d|35\d\d|1330)(?:\.|$)", code):
            continue
        labels = {lang: node["preferredLabel"][lang] for lang in ("en", "sk") if node["preferredLabel"].get(lang)}
        aliases = [alias for lang in labels for alias in (node.get("alternativeLabel", {}).get(lang) or [])]
        rows.append({"uri": uri, "code": code, "labels": labels, "aliases": aliases,
                     **{key: [ref["uri"] for ref in node["_links"].get(link, [])]
                        for key, link in (("essential", "hasEssentialSkill"), ("optional", "hasOptionalSkill"))}})
    return rows


def download(out, size=150):
    if out.exists():
        raise ValueError("Choose a new file to preserve the pinned catalogue")
    query = {"isInScheme": "http://data.europa.eu/esco/concept-scheme/occupations", "selectedVersion": VERSION,
             "language": "en", "limit": size, "viewObsolete": "false"}
    cache = out.parent / "downloads" / digest([API, query])
    rows, seen = [], set()
    offset = 0
    total = None
    with httpx.Client(timeout=90, follow_redirects=True) as client:
        while total is None or len(seen) < total:
            path = cache / f"{offset}.json"
            if not path.exists():
                for attempt in range(4):
                    try:
                        response = client.get(API, params=query | {"offset": offset})
                        response.raise_for_status()
                        break
                    except httpx.HTTPError:
                        if attempt == 3:
                            raise
                        time.sleep(2 ** attempt)
                data = response.json()
                ids = [r["uri"] for r in data["concepts"]]
                if not ids or data["offset"] != offset or data["count"] != len(ids):
                    raise ValueError("Incomplete occupation response")
                write_json(path, {"ids": ids, "rows": extract_page(data), "total": data["total"]})
                time.sleep(0.35)
            part = read_json(path)
            total = total or part["total"]
            if not part["ids"] or total != part["total"] or len(set(part["ids"]) - seen) != len(part["ids"]):
                raise ValueError("Inconsistent catalogue pages")
            rows.extend(part["rows"])
            seen.update(part["ids"])
            offset += 1
            print(f"{len(seen)}/{total} occupations, {len(rows)} IT", flush=True)
    if not rows or len(seen) != total:
        raise ValueError("Incomplete ESCO catalogue")
    write_json(out, {"esco_version": VERSION, "source": API, "total": total, "occupations": rows})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT)
    parser.add_argument("--size", type=int, default=150)
    args = parser.parse_args()
    download(args.out, args.size)

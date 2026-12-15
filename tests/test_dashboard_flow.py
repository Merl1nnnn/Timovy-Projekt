"""Browser integration test with a tiny, offline sample. No models or collector needed."""
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright


def test_navigation_scope_and_review_visibility():
    def job(n, skill, date, kind="technology", review=False):
        return {"site": "profesia", "id": str(n), "title": f"Sample {n}", "company": f"A{n}",
                "source_url": f"https://example.org/{n}", "required_skills": [skill],
                "nice_to_have_skills": [], "skills": [{"canonical": skill, "type": kind}],
                "low_confidence": False, "review_required": review, "seniority_source": "experience",
                "seniority": "senior", "scraped_at": f"2026-11-{date}T00:00:00Z"}

    sample = {"dataset_kind": "real", "generated_at": "2026-11-20T00:00:00Z", "jobs": [
        job(1, "Python", 13), job(2, "Python", 18), job(3, "Rust", 18, review=True),
        job(4, "French", 18, "human_language")]}
    for index, row in enumerate(sample["jobs"]):
        for name in ["SQL", "Docker", "English"] + (["Java"] if index < 2 else []):
            row["required_skills"].append(name)
            row["skills"].append({"canonical": name, "type": "human_language" if name == "English" else "technology"})
    handler = partial(SimpleHTTPRequestHandler, directory=Path(__file__).resolve().parents[1] / "frontend")
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.set_default_timeout(5000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/data/jobs_real.json", lambda route: route.fulfill(
                content_type="application/json", body=json.dumps(sample)))
            page.goto(f"http://127.0.0.1:{server.server_port}/?data=real#/technologies")
            page.wait_for_selector("#category-rows td")
            assert "French" not in page.inner_text("#category-rows")
            page.fill("#skill-search", "Rust")
            assert page.inner_text("#skill-catalog .skill-chip-count") == "0"
            assert "+1" in page.inner_text("#skill-catalog")
            page.fill("#skill-search", "Python")
            page.click("#skill-catalog button")
            assert page.inner_text("#analytics-count") == "2"
            page.fill("#analytics-from", "2026-11-18")
            page.dispatch_event("#analytics-from", "change")
            assert page.inner_text("#analytics-count") == page.inner_text("#skill-catalog .skill-chip-count") == "1"
            page.locator("#shared-results .estimated-level").first.focus()
            assert page.locator("#shared-results .estimate-tip").first.is_visible()
            page.click("#skill-clear")
            page.click('[data-route="languages"]')
            page.wait_for_selector('#category-rows button:has-text("French")')
            page.click('[data-route="analyst"]')
            page.locator("#analyst-quick button", has_text="Python").click()
            assert "Python" in page.inner_text("#analytics-chat-jobs")
            page.click('[data-route="analytics"]')
            page.fill("#analytics-from", "")
            page.dispatch_event("#analytics-from", "change")
            page.select_option("#skill-type", "human_language")
            assert "French" in page.inner_text("#skill-catalog")
            assert "SQL" not in page.inner_text("#skill-catalog")
            assert page.locator("#analytics-skill-pairs button").all_text_contents() == ["Docker + SQL"]
            assert not errors
        finally:
            browser.close()
            server.shutdown()

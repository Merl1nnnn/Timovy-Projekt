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
            page.set_default_navigation_timeout(30000)
            page.set_default_timeout(10000)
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


def test_esco_role_charts_and_static_fallback():
    def posting(n, codes, salary=None):
        return {"site": "test", "id": str(n), "title": f"Role {n}", "company": f"Company {n}",
                "source_url": f"https://example.org/{n}", "required_skills": ["Java", "English"],
                "skills": [{"canonical": "Java", "type": "technology"},
                           {"canonical": "English", "type": "human_language"}],
                "low_confidence": False, "salary_min": salary, "salary_currency": "EUR",
                "occupation_candidates": [{"code": code, "score": 0.6 - i * 0.02,
                                           "labels": {"en": name}} for i, (code, name) in enumerate(codes)]}

    a, b = ("2512.4", "Software developer"), ("2513.5", "Web developer")
    sample = {"dataset_kind": "real", "generated_at": "2026-11-20T00:00:00Z",
              "jobs": [posting(1, [a], 1000), posting(2, [a, b], 3000), posting(3, [])]}
    handler = partial(SimpleHTTPRequestHandler, directory=Path(__file__).resolve().parents[1] / "frontend")
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch()
        try:
            page = browser.new_page()
            page.set_default_navigation_timeout(30000)
            page.set_default_timeout(10000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.route("**/data/jobs_real.json", lambda route: route.fulfill(json=sample))
            page.route("**/api/v1/postings?history=1", lambda route: route.fulfill(
                json=sample | {"esco": {"version": "v1.2.1", "occupations": 2}, "snapshot_id": "test"}))
            url = f"http://127.0.0.1:{server.server_port}/?data=real"
            page.goto(url + "&source=sqlite#/esco", wait_until="domcontentloaded")
            page.wait_for_selector(".esco-rank")
            assert page.locator(".esco-rank").first.get_attribute("data-code") == a[0]
            assert page.inner_text("#esco-count").endswith("3")
            page.select_option("#esco-sort", "salary")
            assert page.locator(".esco-rank").first.get_attribute("data-code") == b[0]
            page.locator(".esco-rank").first.click()
            assert page.inner_text("#esco-count").endswith("1")
            assert page.locator("#esco-rows tbody tr").count() == 1
            assert "3000" in "".join(page.inner_text("#esco-median").split())
            assert "English" not in page.inner_text("#esco-technology")
            assert "Java" in page.inner_text("#esco-technology")
            page.click("#esco-reset")
            page.select_option("#esco-show", "close")
            assert page.locator(".esco-rank").count() == 2
            assert page.inner_text("#esco-count").endswith("1")
            page.select_option("#esco-show", "none")
            assert not page.is_visible("#esco-ranking") and page.inner_text("#esco-median") == "—"
            page.click("#esco-filters")
            assert page.is_visible("#skill-picker")
            page.goto(url + "#/esco", wait_until="domcontentloaded")
            page.wait_for_selector("#esco-coverage-text:not(:empty)")
            assert not page.is_visible("#esco-profile") and not page.is_visible("#esco-ranking")
            assert not errors
        finally:
            browser.close()
            server.shutdown()

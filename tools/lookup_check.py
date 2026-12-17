#!/usr/bin/env python3
"""Test the offline catalogue locally in a fresh desktop and mobile Chrome context."""
import argparse
import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def audit(browser, root, width, height):
    doc = root / "docs" / "lookup.html"
    inventory = json.loads((root / "docs" / "content-audit.json").read_text(encoding="utf8"))
    expected = inventory["pages"]
    queries = inventory["csv_data_rows"]["query-content"]
    expected_files = sum(
        len((root / "archive" / file).read_text(encoding="utf8").splitlines())
        for file in ["responses.jsonl", "probes.jsonl", "representations.jsonl"]
    )
    ctx = browser.new_context(
        viewport=dict(width=width, height=height), offline=True, service_workers="block"
    )
    outside = []

    def block(route):
        if route.request.url.startswith("file:"):
            return route.continue_()
        outside.append(route.request.url)
        return route.abort()

    ctx.route("**/*", block)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.goto(doc.resolve().as_uri())

    def count():
        page.wait_for_timeout(170)
        result = page.locator("#count").inner_text()
        return int(re.search(r"of ([\d,]+)", result)[1].replace(",", "")) if result != "No matches" else 0

    assert count() == expected
    page.locator("#next").click()
    assert page.locator("#count").inner_text().startswith("25")
    page.locator("#prev").click()
    page.locator("#search").fill("montreal")
    plain = count()
    page.locator("#search").fill("MONTRÉAL")
    assert count() == plain and plain > 0
    page.locator("#language").select_option("fr")
    page.locator("#kind").select_option("cities")
    assert count() > 0
    page.locator("article summary").first.click()
    assert page.locator("article pre").first.is_visible()
    page.locator("#clear").click()
    page.locator("#state").select_option("Unreachable")
    assert count() == inventory["links"]["unreachable"]
    page.locator("#queryMode").click()
    assert count() == queries
    page.locator("#language").select_option("fr")
    assert count() == 1
    assert page.locator("article a").first.get_attribute("href").endswith("/embed/calculator?lang=fr")
    page.locator("#assetMode").click()
    assert count() == expected_files
    page.locator("#state").select_option("404")
    broken = count()
    assert broken > 0
    page.locator("#search").fill("/fr/free-cost-calculator")
    assert count() > 0
    page.locator("#clear").click()
    assert count() == expected_files
    page.locator("#pageMode").click()
    assert count() == expected
    overflow = page.evaluate("document.documentElement.scrollWidth-innerWidth")
    ctx.close()
    assert not (outside or errors or overflow > 0), (errors, outside, overflow)
    return dict(
        viewport=[width, height],
        pages=expected,
        query_variants=queries,
        resources=expected_files,
        not_found=broken,
        accent_folded_matches=plain,
        errors=errors,
        external_requests=outside,
        overflow=overflow,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=ROOT)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome", headless=True, args=["--disable-background-networking"]
        )
        print(
            json.dumps(
                dict(
                    browser=browser.version,
                    checks=[audit(browser, args.root, w, h) for w, h in [(1440, 900), (390, 844)]],
                ),
                indent=2,
            )
        )
        browser.close()

"""Walks the guided path in a browser and saves screenshots: walk.py <url> <outdir>."""

import sys

from playwright.sync_api import expect, sync_playwright

url, out = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={"width": 1100, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    shot = lambda sel, name: page.locator(sel).screenshot(path=f"{out}/{name}.png")  # noqa: E731
    expect(page.locator("#terms")).to_contain_text("2027-12-15", timeout=60000)
    expect(page.locator("#chain")).to_contain_text("ignored: not signed")
    shot("#s1", "1-terms")
    page.locator("#terms a.cite[data-doc='interconnection-amendment-1']").first.click()
    expect(page.locator("#dlg mark")).to_be_visible()
    expect(page.locator("#dlg img")).to_have_js_property("complete", True)
    shot("#dlg", "2-scan")
    page.click("#dlg button")
    for i, name in enumerate(["3-ask", "4-title", "5-absent"]):
        page.locator("#samples button").nth(i).click()
        expect(page.locator("#answer .verdict")).to_be_visible(timeout=330000)
        print(name, page.locator("#answer").inner_text()[:300].replace("\n", " | "))
        shot("#s2", name)
    page.click("#lie")
    expect(page.locator("#lied b.ok")).to_have_count(3)
    shot("#s2", "6-lies")
    expect(page.locator("#risk")).to_contain_text("-15 days of margin", timeout=60000)
    shot("#s3", "7-risk")
    page.uncheck("#scan")
    expect(page.locator("#risk")).to_contain_text("90 days of margin")
    page.check("#scan")
    expect(page.locator("#eval")).to_contain_text("Gate passes", timeout=60000)
    shot("#s4", "8-gate")
    page.click("button[data-v=no_ocr]")
    expect(page.locator("#eval")).to_contain_text("Gate fails")
    shot("#s4", "9-gate-fail")
    page.click("button[data-v=shipped]")
    expect(page.locator("#eval")).to_contain_text("Gate passes")
    page.fill("#cval", "3.0")
    page.click("#cbtn")
    expect(page.locator("#eval")).to_contain_text("expert: 1 wrong")
    page.set_viewport_size({"width": 390, "height": 800})
    print("mobile overflow px", page.evaluate("document.documentElement.scrollWidth - 390"))
    assert not errors, errors
    print("WALK PASS")

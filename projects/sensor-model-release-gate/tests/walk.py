"""walk.py URL OUT.png: the visitor's path at phone and desktop width."""

import sys

from playwright.sync_api import expect, sync_playwright

url, out = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    browser = p.chromium.launch()
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 844})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" and not m.text.startswith("Failed to load resource") else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("requestfailed", lambda r: errors.append(f"request {r.url} {r.failure}") if r.url.startswith(url) else None)
        page.goto(url)
        expect(page.locator("#tour")).to_be_visible()
        page.screenshot(path=out.replace(".png", f"-{width}-open.png"))
        for _ in range(4):
            page.click("#tour-next")
        expect(page.locator("#tour")).to_be_hidden()

        def run(model):
            page.select_option("#model", model)
            page.click("#run")
            expect(page.locator("#verdict")).to_be_visible()

        run("ported")
        expect(page.locator("#checks")).to_contain_text("Failed: C# gives the same score as Python")
        expect(page.locator("#release")).to_be_disabled()
        run("temp")
        expect(page.locator("#checks")).to_contain_text("has no chamber_temp column")
        run("shape")
        expect(page.locator("#verdict")).to_contain_text("Ready to release")
        page.locator("#parts button").first.click()
        expect(page.locator("#part svg")).to_be_visible()
        page.click("#release")
        expect(page.locator("#shipped")).to_have_text("Curve shape")
        page.screenshot(path=out.replace(".png", f"-{width}-done.png"), full_page=True)
        page.click("#rollback")
        expect(page.locator("#shipped")).to_have_text("Shipped rule")
        page.fill("#limit", "")
        page.click("#run")
        expect(page.locator("#error")).to_contain_text("limit")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"sideways scroll at {width}"
        assert not errors, errors
        page.close()
        print(f"walk ok at {width}")
    browser.close()

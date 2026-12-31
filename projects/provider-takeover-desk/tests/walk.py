"""python3 tests/walk.py URL OUT.png : uses every control at phone and desktop width."""
import sys

from playwright.sync_api import expect, sync_playwright

url, out = sys.argv[1], sys.argv[2]

with sync_playwright() as p:
    browser = p.chromium.launch()
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 800})
        errors = []
        page.on("pageerror", lambda e, log=errors: log.append(str(e)))
        page.goto(url)
        expect(page.locator("#result")).to_contain_text("Not rehearsed yet")
        page.screenshot(path=out.replace(".png", f"-{width}.png"), full_page=True)
        page.click("#start-tour")
        for _ in range(5):
            expect(page.locator("#tour")).to_be_visible()
            page.click("#tour-next")
        expect(page.locator("#tour")).to_be_hidden()
        page.click("#remove")
        expect(page.locator("#verdict")).to_contain_text("10 things break: 0 of 3")
        page.check("input[value=claims-restore]")
        expect(page.locator("#result")).to_contain_text("does not count yet")
        page.click("#all")
        expect(page.locator("#verdict")).to_contain_text("Nothing breaks: 3 of 3")
        page.screenshot(path=out.replace(".png", f"-done-{width}.png"), full_page=True)
        for n, text in ((1, "SERVICE DESK RUNBOOK"), (2, "import {"), (0, "CUTOVER PLAN")):
            page.locator("#papers button").nth(n).click()
            expect(page.locator("#paper")).to_contain_text(text)
        page.click("#copy")
        expect(page.locator("#copy")).not_to_have_text("Copy")
        page.locator("#tabs button").nth(1).click()
        expect(page.locator("#name")).to_contain_text("Member document store")
        page.click("#none")
        expect(page.locator("#result")).to_contain_text("Not rehearsed yet")
        page.click("#find")
        expect(page.locator("#found")).to_contain_text("Paste an export first")
        for cloud, text in (("azure", "3 outside grants"), ("aws", "2 outside grants")):
            page.click(f"#ex-{cloud}")
            expect(page.locator("#text")).not_to_have_value("")
            page.click("#find")
            expect(page.locator("#found")).to_contain_text(text)
        inner = page.evaluate("document.documentElement.scrollWidth")
        assert inner <= width, f"page is {inner} px wide at {width}"
        page.click("#start-tour")
        page.screenshot(path=out.replace(".png", f"-tour-{width}.png"))
        assert not errors, errors
        page.close()
        print(f"walk ok at {width}")
    browser.close()

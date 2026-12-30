"""python3 tests/walk.py URL OUT.png : uses every control at phone and desktop width."""
import sys

from playwright.sync_api import expect, sync_playwright

url, out = sys.argv[1], sys.argv[2]
FIXES = [("vpn_udp_3478", "allowed"), ("session_refresh", "accept"), ("profile_queues", "with Claims"), ("number_match", "digits only")]

with sync_playwright() as p:
    browser = p.chromium.launch()
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 800})
        errors = []
        page.on("pageerror", lambda e, log=errors: log.append(str(e)))
        page.goto(url)
        expect(page.locator("#result")).to_contain_text("calls fail now")
        page.screenshot(path=out.replace(".png", f"-{width}.png"), full_page=True)
        page.click("#start-tour")
        for _ in range(5):
            expect(page.locator("#tour")).to_be_visible()
            page.click("#tour-next")
        expect(page.locator("#tour")).to_be_hidden()
        for n, (key, value) in enumerate(FIXES):
            page.locator("#tickets button").nth(n).click()
            expect(page.locator(f"#{key}")).to_be_visible()
            expect(page.locator("#result")).to_contain_text("calls fail now")
            page.click("#replay")
            expect(page.locator("#result")).to_contain_text("Still failing")
            page.select_option(f"#{key}", value)
            page.click("#replay")
            expect(page.locator("#result")).to_contain_text("Fixed: 0 of 48")
            expect(page.locator("#text")).to_contain_text("Replay passed")
        page.click("#copy")
        expect(page.locator("#copy")).not_to_have_text("Copy report")
        page.click("#check")
        expect(page.locator("#checked")).to_contain_text("Paste call records first")
        page.click("#example")
        expect(page.locator("#csv")).not_to_have_value("")
        page.click("#check")
        expect(page.locator("#checked")).to_contain_text("session refresh")
        inner = page.evaluate("document.documentElement.scrollWidth")
        assert inner <= width, f"page is {inner} px wide at {width}"
        page.click("#start-tour")
        page.screenshot(path=out.replace(".png", f"-tour-{width}.png"))
        assert not errors, errors
        page.close()
        print(f"walk ok at {width}")
    browser.close()

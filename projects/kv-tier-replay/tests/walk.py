"""Browser walk: walk.py URL OUT.png [ignored]. One phone and one desktop width."""

import sys

from playwright.sync_api import expect, sync_playwright

url, out = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    browser = p.chromium.launch()
    for width, height in ((390, 844), (1280, 800)):
        page = browser.new_context(viewport={"width": width, "height": height}, is_mobile=width < 500, has_touch=width < 500).new_page()
        errors = []
        page.on("console", lambda m, errors=errors: m.type == "error" and "422" not in m.text and errors.append(m.text))
        page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
        page.goto(url)

        def button(name, page=page):
            return page.get_by_role("button", name=name, exact=True)

        def wide(page=page):
            return page.evaluate("document.documentElement.scrollWidth - innerWidth")

        expect(page.locator("#trace")).not_to_have_value("", timeout=30000)
        page.screenshot(path=out.replace(".png", f"-{width}-open.png"))
        button("Take the tour").click()
        for _ in range(5):
            button("Next").click()
        expect(page.locator("#tourText")).to_contain_text("6 of 6", timeout=60000)
        expect(page.locator("#headline")).to_contain_text("700 requests")
        page.screenshot(path=out.replace(".png", f"-{width}-tour.png"))
        button("Done").click()
        expect(page.locator(".lit")).to_have_count(0)
        assert wide() <= 0, f"sideways scroll {wide()} at {width}"
        page.screenshot(path=out.replace(".png", f"-{width}-full.png"), full_page=True)
        page.fill("#nvme_gbps", "3")
        button("Replay the requests").click()
        expect(page.locator("#breakeven")).to_contain_text("not worth it")
        page.get_by_text("The requests (paste your own)").click()
        page.fill("#trace", "0,app,s1,900,600")
        button("Replay the requests").click()
        expect(page.locator("#error")).to_contain_text("line 1: system_tokens")
        page.fill("#trace", "0,app,s1,4096,8192\n5,app,s2,4096,6000")
        button("Replay the requests").click()
        expect(page.locator("#headline")).to_contain_text("2 requests")
        assert wide() <= 0, f"sideways scroll {wide()} at {width}"
        assert not errors, errors
        print("ok", width)
    browser.close()

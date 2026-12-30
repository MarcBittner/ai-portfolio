import sys
from playwright.sync_api import expect, sync_playwright

url, out = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    browser = p.chromium.launch()
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 844})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))

        def shot(name):
            over = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            page.screenshot(path=f"{out}/{width}-{name}.png", full_page=True)
            print(width, name, "overflow", over)

        page.goto(url)
        expect(page.get_by_text("alerts not yet looked at")).to_be_visible()
        print(width, page.get_by_text("alerts not yet looked at").inner_text())
        shot("1-queue")
        page.get_by_role("button", name="Glowhaus Beauty").click()
        expect(page.get_by_role("img")).to_be_visible()
        page.get_by_role("button", name="False alarm").click()
        expect(page.get_by_text("7 of 8 alerts not yet looked at")).to_be_visible()
        page.get_by_role("button", name="What really happened").click()
        shot("2-case")
        page.get_by_role("tab", name="Monitors").click()
        late = page.get_by_role("region", name="Missed first instalments")
        for limit in ("9", "8", "9"):
            late.get_by_label("Limit (%)").fill(limit)
            late.get_by_role("button", name="Replay").click()
            expect(late.get_by_text("Your rule:")).to_be_visible()
            print(width, limit, late.get_by_text("Now:").inner_text(), "|", late.get_by_text("Your rule:").inner_text())
        shot("3-monitors")
        late.get_by_role("button", name="Publish").click()
        expect(page.get_by_text("Missed first instalments (your rule)")).to_be_visible()
        page.get_by_role("tab", name="Queue").click()
        expect(page.get_by_text("7 of 8 alerts not yet looked at")).to_be_visible()
        page.get_by_role("tab", name="Your data").click()
        page.get_by_role("button", name="Fill in an example").click()
        page.get_by_role("button", name="Run the monitors").click()
        expect(page.get_by_text("Loaded. Open the queue.")).to_be_visible()
        shot("4-data")
        page.get_by_role("tab", name="Queue").click()
        expect(page.get_by_text("Corner Shop").first).to_be_visible()
        shot("5-own")
        page.get_by_role("tab", name="Your data").click()
        page.get_by_label("CSV").first.fill("merchant,date\nA,2026-01-01")
        page.get_by_role("button", name="Run the monitors").click()
        expect(page.get_by_text("the first line lacks")).to_be_visible()
        page.get_by_role("button", name="Reset").click()
        expect(page.get_by_text("Back to the sample")).to_be_visible()
        print(width, "errors", [e for e in errors if "422" not in e])
    browser.close()

"""python tests/walk.py URL OUTDIR: every tour step and control in a browser at 390 and 1280 px."""
import sys

from playwright.sync_api import expect, sync_playwright

url, out = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    browser = p.chromium.launch()
    for width in (390, 1280):
        page = browser.new_page(viewport={"width": width, "height": 844})
        errors = []
        page.on("console", lambda m, seen=errors: seen.append(m.text) if m.type == "error" and "422" not in m.text else None)
        page.on("pageerror", lambda e, seen=errors: seen.append(str(e)))
        page.goto(url)
        expect(page.locator("#tick")).to_contain_text("tick 0")
        wants = [("#clusters", "train"), ("#clusters", "Ready: 3 of 3"), ("#log", "fencing token 1 is older"), ("#inv", "BROKEN"), ("#log", "cordoned and quarantined"), ("#log", "goes back to 1.31.6"), ("#log", "finalizer removed")]
        for i, (where, text) in enumerate(wants):
            page.click("#tdo")
            expect(page.locator(where)).to_contain_text(text, timeout=30000)
            expect(page.locator("#reset")).to_be_enabled(timeout=30000)
            page.screenshot(path=f"{out}/{width}-step{i + 1}.png")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"sideways scroll at {width}, step {i + 1}"
            if i < len(wants) - 1:
                page.click("#tnext")
        page.click("#reset")
        page.fill("#name", "x" * 30)
        page.fill("#gpu", "")
        page.click("#create")
        expect(page.locator("#err")).to_contain_text("metadata.name")
        expect(page.locator("#err")).to_contain_text("spec.gpuNodes")
        for button in ("#step", "#kill", "#kill", "#backend", "#checks", "#checks"):
            page.click(button)
            expect(page.locator(button)).to_be_enabled()
        page.click("#fail")
        expect(page.locator("#err")).to_contain_text("no node is serving")
        page.fill("#name", "web")
        page.fill("#gpu", "2")
        page.click("#create")
        page.click("#run")
        expect(page.locator("#clusters")).to_contain_text("Ready: 2 of 2", timeout=30000)
        page.click("summary")
        expect(page.locator("pre")).to_contain_text("finalizers")
        page.select_option("#rv", "1.32.2")
        page.click("#roll")
        page.click("#run")
        expect(page.locator("#rs")).to_contain_text("complete", timeout=30000)
        page.click("[data-del=web]")
        page.click("#run")
        expect(page.locator("#clusters")).to_contain_text("No cluster yet", timeout=30000)
        page.screenshot(path=f"{out}/{width}-full.png", full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        page.close()
        print("ok", width)
    browser.close()

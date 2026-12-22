import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1], sys.argv[2]
STEPS = [
    "reset",
    "b1",
    "b2",
    "b2",
    "b2",
    "b3a",
    "b3b",
    "b3c",
    "b4a",
    "b4b",
    "b4c",
    "b4d",
    "b5a",
    "b5b",
    "b5c",
    "b5a",
    "b6a",
    "b6b",
    "b6c",
    "b6d",
    "b6e",
    "b7",
]
with sync_playwright() as p:
    browser = p.chromium.launch(args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1100, "height": 1400})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/*cloudflareinsights*/**", lambda r: r.abort())
    page.goto(URL, wait_until="domcontentloaded", timeout=60000)
    for step in STEPS:
        out = page.get_attribute("#" + step, "data-out") or "o6"
        page.eval_on_selector("#" + out, "e => e.textContent = ''")
        page.click("#" + step)
        page.wait_for_function("id => document.getElementById(id).textContent", arg=out, timeout=30000)
        print(step, " ".join(page.inner_text("#" + out).split())[:170])
    assert '"ready_to_cut_over": true' in page.inner_text("#o5")
    page.screenshot(path=OUT, full_page=True)
    assert not errors, errors
    browser.close()

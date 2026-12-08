"""Browser walk of the guided path. Usage: python tests/walk_ui.py <base-url> <out-dir>"""

import sys

from playwright.sync_api import sync_playwright

url, out = sys.argv[1].rstrip("/"), sys.argv[2]


def expect(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(f"WALK FAILED: {msg}")


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 1000})
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.set_default_timeout(60_000)
    pg.goto(url + "/")
    pg.wait_for_selector("#doclist .doc")
    expect(pg.locator("#doclist .doc").count() == 9, "bundle not preloaded")
    expect("SSN redacted" in pg.inner_text("#doclist"), "PII badge missing")
    pg.screenshot(path=f"{out}/1-open.png", full_page=True)

    pg.click("#extract-btn")
    pg.wait_for_function("document.querySelector('#extract-status').textContent.includes('terms found')")
    pg.locator("#terms .cite").first.click()
    pg.wait_for_selector("#hl")
    print("extract:", pg.inner_text("#extract-status"))
    print("highlight:", pg.inner_text("#hl"))
    expect(pg.inner_text("#hl").strip() == "180", "sample size citation should highlight 180")
    pg.screenshot(path=f"{out}/2-extract.png", full_page=True)

    pg.click("#tab-ask")
    pg.locator("#guided .guided").nth(2).click()
    pg.wait_for_function("document.querySelector('#answer').textContent.includes('Not found')")
    print("abstain:", pg.inner_text("#answer"))
    pg.screenshot(path=f"{out}/3-abstain.png", full_page=True)
    pg.locator("#guided .guided").nth(1).click()
    pg.wait_for_function("document.querySelector('#answer').textContent.includes('citation verified')")
    expect("40 U/L" in pg.inner_text("#answer"), "scan value not repaired")
    print("scan answer:", pg.inner_text("#answer"))

    pg.click("#tab-review")
    pg.wait_for_selector("#queue .doc")
    pg.locator("#queue .doc").first.locator("button.approve").click()
    pg.wait_for_function(
        "document.querySelector('#audit').textContent.includes('eval-case-added')", timeout=15_000
    )
    pg.screenshot(path=f"{out}/4-review.png", full_page=True)
    print("audit:", pg.inner_text("#audit")[:200])

    pg.click("#tab-eval")
    pg.wait_for_function("document.querySelectorAll('#eval-variants tbody tr').length>=6")
    text = pg.inner_text("#eval-variants")
    print("eval:", text)
    expect("blocked" in text and "pass" in text, "gate verdicts missing")
    pg.screenshot(path=f"{out}/5-eval.png", full_page=True)
    expect(not errs, f"page errors: {errs}")
    b.close()
print("WALK OK")

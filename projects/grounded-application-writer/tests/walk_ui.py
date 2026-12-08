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
    pg.set_default_timeout(120_000)
    pg.goto(url + "/")
    pg.wait_for_selector("#facts .fact")
    expect(pg.locator("#facts .fact").count() == 14, "facts not loaded")
    pg.click("#draft-btn")
    pg.wait_for_selector("#out .sent")
    expect("gap" in pg.inner_text("#map"), "gap not shown")
    expect(pg.locator("#out .sent.bad").count() == 0, "offline draft has a rejected sentence")
    pg.screenshot(path=f"{out}/1-offline.png", full_page=True)

    pg.select_option("#engine", "llm")
    pg.click("#draft-btn")
    pg.wait_for_function("document.querySelector('#out').textContent.includes('Answered by') || document.querySelector('#out').textContent.includes('Fell back')")
    print("llm:", pg.inner_text("#out")[:600])
    expect(pg.locator("#out .sent").count() >= 1, "no sentence after model draft")
    pg.screenshot(path=f"{out}/2-llm.png", full_page=True)

    pg.locator("#questions .q").first.click()
    pg.wait_for_selector("#answer .sent")
    pg.screenshot(path=f"{out}/3-answer.png", full_page=True)

    pg.click("#tab-check")
    pg.click("#chk-btn")
    pg.wait_for_selector("#chk-sum")
    expect("4 of 4" in pg.inner_text("#chk-sum"), "bad draft not fully rejected")
    expect("52" in pg.inner_text("#chk-out"), "number flag missing")
    pg.screenshot(path=f"{out}/4-check.png", full_page=True)

    pg.click("#tab-eval")
    pg.wait_for_selector("#eval-tab tr:nth-child(3)")
    expect("BLOCKED" in pg.inner_text("#eval-tab"), "gate does not block variants")
    pg.screenshot(path=f"{out}/5-eval.png", full_page=True)
    expect(not errs, f"page errors: {errs}")
    b.close()
print("WALK OK")

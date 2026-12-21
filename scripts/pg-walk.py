import sys
from playwright.sync_api import sync_playwright
u = sys.argv[1]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1280, "height": 1000})
    pg.goto(u, wait_until="load", timeout=60000)
    pg.wait_for_selector("#fleet tr[data-db]")
    print("FLEET", pg.locator("#fleet tr[data-db]").count(), "rows")
    pg.screenshot(path="ui-walk-out/1-fleet.png", full_page=True)
    pg.locator("#dry").click()
    pg.wait_for_selector("#log div")
    print("DRY", pg.inner_text("#outcome"))
    pg.locator("#apply").click()
    pg.wait_for_function("()=>document.querySelector('#outcome').textContent.includes('applied')||document.querySelector('#outcome').textContent.includes('refused')||document.querySelector('#outcome').textContent.includes('rolled')")
    print("APPLY", pg.inner_text("#outcome"))
    pg.screenshot(path="ui-walk-out/2-runbook.png", full_page=True)
    btns = pg.locator("#samples button")
    print("SAMPLES", btns.count())
    for i in range(btns.count()):
        btns.nth(i).click()
        pg.wait_for_function("()=>document.querySelector('#verdict').textContent.includes('Verdict')")
        print("GATE", i, pg.inner_text("#verdict"))
        pg.screenshot(path=f"ui-walk-out/3-gate{i}.png", full_page=True)

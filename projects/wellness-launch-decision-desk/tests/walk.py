import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1100, "height": 1200})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.click('[data-id="F1"]')
    pg.wait_for_selector("#detail input", timeout=20000)
    print(pg.inner_text("#roll"))
    assert "canary" in pg.inner_text("#roll")
    pg.uncheck('input[data-k="rollback"]')
    pg.wait_for_function("document.querySelector('#roll').innerText.includes('blocked')", timeout=20000)
    print(pg.inner_text("#roll"))
    pg.click('[data-id="F2"]')
    pg.wait_for_function("document.querySelector('#detail h2').innerText.includes('hold')", timeout=20000)
    print(pg.inner_text("#detail"))
    pg.screenshot(path=OUT, full_page=True)
    assert not errs, errs
    b.close()

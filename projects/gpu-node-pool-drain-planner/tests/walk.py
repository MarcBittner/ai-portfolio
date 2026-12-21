import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1]
OUT = sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1100, "height": 1400})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_selector(".card", timeout=30000)
    print(pg.inner_text("#main")[:400])
    pg.click('[data-s="h100"]')
    pg.wait_for_selector("text=chat-70b", timeout=30000)
    txt = pg.inner_text("#main")
    print(txt[:900])
    assert "unsafe" in txt and "Wave 2" in txt
    pg.click('[data-t="audit"]')
    pg.wait_for_selector("text=Resizable BAR", timeout=30000)
    pg.screenshot(path=OUT, full_page=True)
    assert not errs, errs
    b.close()

import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1]
OUT = sys.argv[2]
with sync_playwright() as p:
    host = URL.split("/")[2]
    extra = [a for a in sys.argv[4:]]
    b = p.chromium.launch(args=["--no-sandbox"] + extra + ([f"--host-resolver-rules=MAP {host} {sys.argv[3]}"] if len(sys.argv) > 3 and sys.argv[3] else []))
    pg = b.new_page(viewport={"width": 1100, "height": 1400})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("requestfailed", lambda r: print("requestfailed", r.url, r.failure))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.click('button[data-s="rounding"]')
    pg.wait_for_selector("text=Outcome:", timeout=30000)
    print(pg.inner_text("#trace"))
    pg.click("#go")
    pg.wait_for_selector("#out .v", timeout=30000)
    print(pg.inner_text("#out"))
    pg.click("#b1")
    pg.click("#rc")
    pg.wait_for_function("document.getElementById('lg').innerText.includes('Incremental')")
    print(pg.inner_text("#lg"))
    pg.screenshot(path=OUT, full_page=True)
    assert not errs, errs
    b.close()

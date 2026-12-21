import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1]
OUT = sys.argv[2]
with sync_playwright() as p:
    host = URL.split("/")[2]
    extra = sys.argv[4:]
    rules = [f"--host-resolver-rules=MAP {host} {sys.argv[3]}"] if len(sys.argv) > 3 and sys.argv[3] else []
    b = p.chromium.launch(args=["--no-sandbox", *extra, *rules])
    pg = b.new_page(viewport={"width": 1100, "height": 1500})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_selector("tr.row")
    pg.click("tr.row[data-id=S2]")
    assert "Privacy review" in pg.inner_text("#detail")
    pg.click("#t-plan")
    pg.click("#b-ask")
    pg.wait_for_selector("text=Plan is blocked", timeout=30000)
    assert "change-board slots" in pg.inner_text("#out")
    pg.click("#b-note")
    pg.wait_for_timeout(8000)
    print(pg.inner_text("#out"))
    pg.click("#b-prop")
    pg.wait_for_selector("text=Plan can go ahead", timeout=30000)
    pg.click("#t-live")
    pg.wait_for_selector("text=Expense-report classifier")
    pg.screenshot(path=OUT, full_page=True)
    assert not errs, errs
    b.close()

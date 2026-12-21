import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1]
OUT = sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1100, "height": 1000})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_selector("#runout table", timeout=30000)
    pg.click("#scn >> text=bad-release")
    pg.wait_for_selector("text=Outcome: rolled back", timeout=15000)
    pg.screenshot(path=OUT.replace(".png", "-ship.png"), full_page=True)
    pg.click("nav >> text=2 ·")
    pg.click("#dscn >> text=security-slip")
    pg.wait_for_selector("text=tmp-export-q3", timeout=15000)
    pg.screenshot(path=OUT.replace(".png", "-iac.png"), full_page=True)
    pg.click("nav >> text=3 ·")
    pg.click("#oscn >> text=agent-quota")
    pg.wait_for_selector("text=Acknowledged", timeout=15000)
    print(pg.inner_text("#opsout"))
    pg.screenshot(path=OUT, full_page=True)
    assert not errs, errs
    b.close()

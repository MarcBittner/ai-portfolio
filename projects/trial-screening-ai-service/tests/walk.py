import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1100, "height": 1500})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_selector("#eval table")
    pg.click("text=Note tries to override the rules")
    pg.click("#go2")
    pg.wait_for_selector("#dec b")
    print(pg.inner_text("#dec"))
    assert "ineligible" in pg.inner_text("#dec")
    pg.click("text=Kidney function too low")
    pg.click("#go2")
    pg.wait_for_selector("#conf:not([hidden])")
    pg.fill("#who", "Dr Test")
    pg.click("#enroll")
    pg.wait_for_function("document.getElementById('cres').innerText.includes('cannot enroll')")
    pg.click("#hold")
    pg.wait_for_function("document.getElementById('cres').innerText.includes('Recorded')")
    print(pg.inner_text("#cres"))
    pg.click("text=Clean fit")
    pg.click("#go")
    pg.wait_for_function("document.getElementById('src2').innerText.includes(' ms')", timeout=120000)
    print(pg.inner_text("#src2"))
    print(pg.inner_text("#dec"))
    pg.screenshot(path=OUT, full_page=True)
    assert not errs, errs
    b.close()

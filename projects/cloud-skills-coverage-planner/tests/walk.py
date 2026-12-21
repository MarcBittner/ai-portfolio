import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    host = URL.split("/")[2]
    ip = sys.argv[3] if len(sys.argv) > 3 else ""
    b = p.chromium.launch(args=["--no-sandbox"] + ([f"--host-resolver-rules=MAP {host} {ip}"] if ip else []))
    pg = b.new_page(viewport={"width": 1100, "height": 1000})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.click("#go")
    pg.wait_for_selector("#out:not([hidden])", timeout=30000)
    print("risk", pg.inner_text("#r0"), "->", pg.inner_text("#r1"))
    assert "uncovered" in pg.inner_text("#view")
    pg.click("text=Design review")
    assert "DS-HA-001" in pg.inner_text("#view")
    pg.click("text=Certification plan")
    print(pg.inner_text("#view")[:500])
    pg.screenshot(path=OUT, full_page=True)
    assert not errs, errs
    b.close()

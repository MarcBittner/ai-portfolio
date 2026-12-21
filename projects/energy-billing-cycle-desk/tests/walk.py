import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1], sys.argv[2]


def wait_text(pg, text):
    pg.wait_for_function("t => document.body.innerText.includes(t)", arg=text)


with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1100, "height": 1500})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.click("#reset")
    wait_text(pg, "Demo data reset")
    pg.click("#run")
    wait_text(pg, "5 invoices created")
    pg.click("#again")
    wait_text(pg, "0 invoices created, 5 skipped")
    pg.click("#pay")
    wait_text(pg, "Payment evt-2001 applied")
    pg.click("#pay2")
    wait_text(pg, "Duplicate event evt-2001")
    pg.click("#late")
    wait_text(pg, "Refused")
    print(pg.inner_text("#msg"))
    pg.click("tr:nth-child(4) button")
    wait_text(pg, "estimated reads")
    print(pg.inner_text("#inv"))
    pg.click("tr:nth-child(3) button")
    wait_text(pg, "Fixed 12 month")
    print(pg.inner_text("#inv"))
    pg.screenshot(path=OUT, full_page=True)
    assert not errs, errs
    b.close()

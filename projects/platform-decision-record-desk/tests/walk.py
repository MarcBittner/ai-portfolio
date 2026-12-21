import sys

from playwright.sync_api import sync_playwright

url = sys.argv[1].rstrip("/") + "/"
out = sys.argv[2]


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1180, "height": 1000})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(url)
    pg.wait_for_selector("#rank table")
    check("Keep rules in the policy monolith" in pg.inner_text("#rank"), "options ranked")
    pg.select_option("#chosen", "event-service")
    pg.click("#propose")
    pg.wait_for_selector("#perr:has-text('ranks #3')")
    check(True, "non-top choice needs a reason")
    pg.fill("#override", "replay on policy change")
    pg.click("#propose")
    pg.wait_for_selector("#perr:has-text('record an exception')")
    check(True, "standards departure needs an exception")
    for i in pg.query_selector_all("[data-x]"):
        i.fill("pilot with one health plan")
    pg.click("#propose")
    pg.wait_for_selector("#dec .status")
    check(pg.inner_text("#dec .status") == "proposed", "record proposed")
    for n, (name, role) in enumerate((("bo", "engineer"), ("cy", "engineer"), ("di", "architect")), 1):
        pg.fill("#rv", name)
        pg.select_option("#rr", role)
        pg.click("#dec button:text-is('Approve')")
        try:
            pg.wait_for_selector(f"#dec tr:nth-child({n}) td:has-text('{name}')", timeout=8000)
        except Exception:
            print("DEC:", repr(pg.inner_text("#dec")), "| ERRS:", errs)
            raise
        if n == 2:
            pg.wait_for_selector("#dec:has-text('needs one approval from an architect')")
            check(True, "still needs an architect")
    pg.wait_for_selector("#dec .status:has-text('accepted')")
    check("# ADR-001" in pg.inner_text("#adr"), "decision record shown")
    check(not errs, "no page errors")
    pg.screenshot(path=out, full_page=True)
    b.close()

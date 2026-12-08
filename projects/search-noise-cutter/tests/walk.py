"""Browser walk of the guided path. Usage: python walk.py <base-url> <screenshot-dir>."""
import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1], sys.argv[2]
EXPECT = [("4 kept", "3 spam"), ("4 kept", "2 duplicate"), ("4 kept", "2 stale"), ("0 kept", "")]

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 1000})
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="networkidle")
    assert pg.locator("#tryit .tryit-b").count() == 4
    pg.screenshot(path=f"{OUT}/1-open.png", full_page=True)
    for i, (kept, extra) in enumerate(EXPECT):
        pg.locator("#tryit .tryit-b").nth(i).click()
        pg.wait_for_function("document.querySelector('#out:not(.hide)') && "
                             "document.querySelector('#go').textContent === 'Search'")
        pg.wait_for_function("l => document.querySelector('#q').value === l && "
                             "document.querySelector('#prov-note').textContent.includes('Provider')",
                             arg=pg.locator("#tryit .tryit-b").nth(i).inner_text().split("\n")[0])
        fun, ans = pg.inner_text("#funnel"), pg.inner_text("#answer")
        assert kept in fun and extra in fun, (i, fun)
        assert ("Not found" in ans) == (kept == "0 kept"), (i, ans)
        print(i, fun.replace("\n", " "), "|", ans[:160].replace("\n", " "))
        pg.screenshot(path=f"{OUT}/2-q{i + 1}.png", full_page=True)
    pg.locator("#tryit .tryit-b").nth(0).click()
    pg.wait_for_function("document.querySelector('#nd').textContent === '8'")
    assert "buy now" in pg.inner_text("#dropped")
    assert pg.locator("#base .item").count() == 5
    pg.click(".tab[data-t=eval]")
    pg.wait_for_selector("#eval table")
    ev = pg.inner_text("#eval")
    assert "passed" in ev and "FAIL" not in ev, ev
    pg.screenshot(path=f"{OUT}/3-eval.png", full_page=True)
    pg.click(".tab[data-t=search]")
    pg.select_option("#prov", "gateway")
    pg.fill("#q", "can I fly with a lithium power bank")
    pg.click("#go")
    pg.wait_for_function("document.querySelector('#prov-note').textContent.includes('Provider: ') "
                         "&& document.querySelector('#go').textContent === 'Search'", timeout=120000)
    pg.wait_for_function("document.querySelector('#go').textContent === 'Search' && "
                         "!document.querySelector('#go').disabled", timeout=120000)
    note = pg.inner_text("#prov-note")
    print("gateway:", note, "|", pg.inner_text("#answer")[:200].replace("\n", " "))
    assert pg.inner_text("#nk") == "4"
    pg.screenshot(path=f"{OUT}/4-gateway.png", full_page=True)
    assert not errs, errs
    b.close()
print("WALK OK")

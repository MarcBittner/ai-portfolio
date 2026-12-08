"""Browser walk of the guided path. Usage: python walk.py <base-url> <screenshot-dir>."""
import os
import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1], sys.argv[2]
EXPECT = [
    ("ok", "closed at 100.00", "revised later to 98.40"),
    ("ok", "closed at 98.40", "revision of an earlier value of 100.00"),
    ("ok", "returned +3.6%", "2-for-1 split"),
    ("ok", "ranking is AURX", "survivorship"),
    ("not_known", "first arrived on 2024-05-28", ""),
    ("ok", "DLTA left the lake later", ""),
    ("ok", "same security as FJRD", ""),
    ("denied", "agent role cannot read", ""),
    ("abstained", "No security in the lake matches", ""),
]

with sync_playwright() as p:
    b = p.chromium.launch()
    hdr = {"x-forwarded-for": os.environ["WALK_VISITOR"]} if os.environ.get("WALK_VISITOR") else {}
    pg = b.new_page(viewport={"width": 1280, "height": 1000}, extra_http_headers=hdr)
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="networkidle")
    btns = pg.locator("#tryit .tryit-b")
    assert btns.count() == len(EXPECT)
    pg.screenshot(path=f"{OUT}/1-open.png", full_page=True)
    for i, (status, ans, extra) in enumerate(EXPECT):
        btns.nth(i).click()
        pg.wait_for_function(f"document.querySelector('#st') && document.querySelector('#st').textContent === '{status}' "
                             "&& document.querySelector('#go').textContent === 'Ask'")
        pg.wait_for_function("document.querySelector('#digest').textContent.length > 0 || "
                             "document.querySelector('#st').textContent !== 'ok'")
        text = pg.inner_text("#answer")
        assert ans in text, (i, text)
        page = pg.inner_text("#out")
        assert extra in page, (i, extra)
        print(i, status, text[:150].replace("\n", " "))
        pg.screenshot(path=f"{OUT}/2-q{i + 1}.png", full_page=True)
    btns.nth(3).click()
    pg.wait_for_function("document.querySelector('#hind-card') && !document.querySelector('#hind-card').classList.contains('hide')")
    assert pg.locator("#leaks .item").count() == 3
    btns.nth(0).click()
    pg.wait_for_function("!document.querySelector('#ver-card').classList.contains('hide')")
    assert pg.locator("#versions tr").count() == 3
    pg.click(".tab[data-t=feed]")
    pg.wait_for_selector("#feed table")
    feed = pg.inner_text("#feed")
    assert "quarantined" in feed and "failed" in feed and "adj_close_v2" in feed
    pg.screenshot(path=f"{OUT}/3-feed.png", full_page=True)
    pg.click(".tab[data-t=eval]")
    pg.wait_for_selector("#eval table")
    ev = pg.inner_text("#eval")
    assert "passed" in ev and "FAIL" not in ev, ev
    pg.screenshot(path=f"{OUT}/4-eval.png", full_page=True)
    pg.click(".tab[data-t=ask]")
    pg.select_option("#prov", "gateway")
    pg.select_option("#role", "researcher")
    pg.fill("#q", "What was AURX's close on 2024-05-20, as we knew it on 2024-05-31?")
    pg.click("#go")
    pg.wait_for_function("document.querySelector('#go').textContent === 'Ask' && "
                         "document.querySelector('#plan').textContent.includes('Plan source')", timeout=150000)
    pg.wait_for_function("document.querySelector('#go').textContent === 'Ask' && "
                         "!document.querySelector('#go').disabled", timeout=150000)
    print("gateway:", pg.inner_text("#plan").replace("\n", " "), "|", pg.inner_text("#prov-note"), "|",
          pg.inner_text("#answer")[:200].replace("\n", " "))
    assert "100.00" in pg.inner_text("#answer")
    pg.screenshot(path=f"{OUT}/5-gateway.png", full_page=True)
    assert not errs, errs
    b.close()
print("WALK OK")

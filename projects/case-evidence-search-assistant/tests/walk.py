"""Browser walk of the guided path. Usage: python walk.py <base-url> <screenshot-dir>.
Run by .github/workflows/case-walk.yml; fails on an empty answer, a page error or a broken chain."""
import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1], sys.argv[2]
EXPECT = [("21:47", "amended"), ("registered to the shop", ""), ("grey van", ""),
          ("Not found", ""), ("Not found", "")]

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 1000})
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="networkidle")
    assert pg.locator("#tryit .tryit-b").count() == 5
    assert "Incident report" in pg.inner_text("#vmeta")
    pg.screenshot(path=f"{OUT}/1-open.png", full_page=True)
    for i, (needle, tag) in enumerate(EXPECT):
        btn = pg.locator("#tryit .tryit-b").nth(i)
        label = btn.inner_text().split("\n")[0]
        btn.click()
        pg.wait_for_function(
            "l => {const t = document.querySelector('#answer').innerText;"
            " return t.includes('Q: ' + l) && t.includes('Provider:')}", arg=label)
        text = pg.inner_text("#answer")
        assert needle in text, (i, text)
        assert tag in text, (i, text)
        if needle != "Not found":
            assert pg.inner_text("#hl").strip(), "citation did not highlight the source"
        print(i, text[:240].replace("\n", " | "))
        pg.screenshot(path=f"{OUT}/2-q{i + 1}.png", full_page=True)

    pg.select_option("#prov", "gateway")
    pg.fill("#q", "What size is the van tire?")
    pg.click("#go")
    pg.wait_for_function("document.querySelector('#answer').innerText.includes('Provider: gateway')",
                         timeout=90000)
    gw = pg.inner_text("#answer")
    assert "225/75R16" in gw, gw
    assert "extractive" in gw or "model:" in gw, gw
    print("gateway:", gw[-230:].replace("\n", " | "))
    pg.screenshot(path=f"{OUT}/2-gateway.png", full_page=True)
    pg.select_option("#prov", "offline")

    pg.click("#t-review")
    pg.wait_for_function("document.querySelectorAll('#p-review .claim').length >= 2")
    qtext = pg.inner_text("#p-review")
    assert "blood alcohol" in qtext and "23:00" in qtext
    replies = iter(["REC-1", "1", "No tower data is available after 22:10.", "No handset data after 22:10"])
    pg.on("dialog", lambda d: d.accept(next(replies)))
    pg.locator("#p-review .claim", has_text="23:00").get_by_text("Resolve with citation").click()
    pg.wait_for_function("document.querySelector('#p-review').innerText.includes('Answer: No handset')")
    pg.screenshot(path=f"{OUT}/3-review-resolved.png", full_page=True)

    pg.click("#t-audit")
    pg.wait_for_function("document.querySelector('#chain') !== null")
    chain = pg.inner_text("#chain")
    assert "Chain verified" in chain, chain
    assert "queue.resolved" in pg.inner_text("#p-audit")
    pg.screenshot(path=f"{OUT}/4-audit.png", full_page=True)

    pg.click("#t-eval")
    pg.wait_for_selector("#evalsum")
    ev = pg.inner_text("#evalsum") + pg.inner_text("#p-eval")
    assert "PASS" in ev, ev
    pg.screenshot(path=f"{OUT}/5-eval.png", full_page=True)

    pg.click("#t-timeline")
    pg.wait_for_function("document.querySelectorAll('#p-timeline tr').length > 10")
    pg.screenshot(path=f"{OUT}/6-timeline.png", full_page=True)
    assert not errs, errs
    b.close()
print("WALK OK")

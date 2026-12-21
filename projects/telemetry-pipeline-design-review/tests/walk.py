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
    pg.click("#go")
    pg.wait_for_selector("#f .card", timeout=30000)
    cards = pg.locator("#f .card").count()
    print("findings", cards)
    assert cards == 11, cards

    agent = pg.locator("#f .card", has_text="AI-drafted design not reviewed")
    agent.locator("input").fill("dana")
    agent.get_by_role("button", name="Approve").click()
    pg.wait_for_function("document.querySelector('#f').innerText.includes('approved')")
    agent.get_by_role("button", name="Apply (simulated)").click()
    pg.wait_for_function("!document.querySelector('#f').innerText.includes('AI-drafted design not reviewed')")
    assert pg.locator("#f .card").count() == 10

    blocked = pg.locator("#f .card", has_text="per-tenant-migration").filter(has_text="Release ready without architect sign-off")
    print(blocked.inner_text())
    assert "Technical Leadership Committee" in blocked.inner_text()

    pg.locator("#f .card").first.get_by_role("button", name="Explain").click()
    pg.wait_for_function("document.querySelector('#f').innerText.includes('[')", timeout=30000)
    pg.screenshot(path=OUT, full_page=True)
    pg.click('[data-tab="a"]')
    print(pg.inner_text("#a"))
    pg.click('[data-tab="e"]')
    pg.wait_for_function("document.querySelector('#e').innerText.includes('TP-REL-001')", timeout=30000)
    print(pg.inner_text("#e"))
    assert not errs, errs
    b.close()

"""Browser walk of the guided path. Usage: python tests/walk_ui.py <base-url> <out-dir>"""

import sys

from playwright.sync_api import sync_playwright

url, out = sys.argv[1].rstrip("/"), sys.argv[2]


def expect(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(f"WALK FAILED: {msg}")


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 1000})
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.set_default_timeout(90_000)
    pg.goto(url + "/")
    pg.wait_for_selector("#rings tbody tr")
    t = pg.inner_text("#rings")
    expect("88.9%" in t and "50%" in t and "halt" in t, "ring gate does not show the console/agent gap")
    pg.screenshot(path=f"{out}/1-open.png", full_page=True)

    pg.click("#lower-pilot")
    pg.wait_for_function("document.querySelector('#rings tbody').rows[1].textContent.includes('healthy')")
    expect("blocked by ring2-broad" in pg.inner_text("#rings"), "block did not move to the broad ring")
    pg.screenshot(path=f"{out}/2-lowered.png", full_page=True)
    pg.click("#break-policy")
    pg.wait_for_function("document.querySelector('#policy-errors').textContent.includes('increase')")
    pg.screenshot(path=f"{out}/3-broken.png", full_page=True)
    pg.click("#reset-policy")

    pg.click("#tab-fail")
    pg.wait_for_selector("#clusters tbody tr")
    pg.click("#nar-off")
    pg.wait_for_function("document.querySelector('#narrative').textContent.includes('ACTION:')")
    pg.click("#nar-llm")
    pg.wait_for_function("document.querySelector('#nar-meta').textContent.includes('Source')")
    pg.wait_for_function("!document.querySelector('#narrative').textContent.includes('working')")
    print("narrative meta:", pg.inner_text("#nar-meta"))
    pg.click("#propose")
    pg.click("#proposal button.act")
    pg.wait_for_function("document.querySelector('#proposal').textContent.includes('simulated')")
    pg.wait_for_function("document.querySelector('#audit').textContent.includes('approved')")
    pg.screenshot(path=f"{out}/4-failures.png", full_page=True)

    pg.click("#tab-osq")
    pg.click("#ask-off")
    pg.wait_for_function("document.querySelector('#qres').textContent.includes('no fresh result')")
    expect("26100.2894" in pg.inner_text("#qres"), "query result missing")
    pg.screenshot(path=f"{out}/5-query.png", full_page=True)
    pg.fill("#sql", "SELECT * FROM hosts")
    pg.click("#run-sql")
    pg.wait_for_function("document.querySelector('#lint').textContent.includes('select-star')")
    pg.click("#ask-llm")
    pg.wait_for_function("document.querySelector('#qmeta').textContent.includes('Query source')")
    print("llm query meta:", pg.inner_text("#qmeta"))
    pg.screenshot(path=f"{out}/6-llm-query.png", full_page=True)

    pg.click("#tab-eval")
    pg.wait_for_function("document.querySelectorAll('#eval tbody tr').length>=5")
    expect("blocked" not in pg.inner_text("#eval"), "eval gate blocked")
    pg.screenshot(path=f"{out}/7-eval.png", full_page=True)
    expect(not errs, f"page errors: {errs}")
    print("WALK OK")
    b.close()

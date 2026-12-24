"""Browser walk of the guided path. Usage: python tests/walk_ui.py <base-url> <out-dir>"""

import sys

from playwright.sync_api import sync_playwright

url, out = sys.argv[1].rstrip("/"), sys.argv[2]


def expect(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(f"WALK FAILED: {msg}")


def phone_fits(pg) -> None:
    pg.set_viewport_size({"width": 390, "height": 844})
    width = pg.evaluate("document.documentElement.scrollWidth")
    expect(width == 390, f"page scrolls sideways at phone width: {width}")
    pg.set_viewport_size({"width": 1360, "height": 1000})


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1360, "height": 1000})
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.set_default_timeout(90_000)
    pg.goto(url + "/")
    pg.wait_for_selector("#steps tbody tr")
    expect("matches no boundary" in pg.inner_text("#steps"), "first PC does not show the boundary gap")
    expect("halt" in pg.inner_text("#rings"), "no ring is halted")
    phone_fits(pg)
    pg.screenshot(path=f"{out}/1-open.png", full_page=True)

    pg.click("#change")
    pg.wait_for_selector("#change-text:visible")
    expect("Backout:" in pg.inner_text("#change-text"), "no change request")
    pg.click("#change-model")
    pg.wait_for_function("document.querySelector('#change-meta').textContent.toLowerCase().includes('model')")
    print("model path:", pg.inner_text("#change-meta"))
    pg.click("#approve")
    pg.wait_for_function("document.querySelector('#steps tbody').textContent.includes('is in BG-WFC')")

    pg.fill("#pc", "NVH-LAB-0003")
    pg.click("#trace")
    pg.wait_for_function("document.querySelector('#log').textContent.includes('task sequence')")
    pg.locator("#steps summary").first.click()
    phone_fits(pg)
    pg.screenshot(path=f"{out}/2-osd.png", full_page=True)

    while pg.locator("#queue button[data-pc]").count():
        n = pg.locator("#audit li").count()
        pg.locator("#queue button[data-pc]").first.click()
        pg.wait_for_function("name => document.querySelector('#chain-title').textContent.startsWith(name)",
                             arg=pg.locator("#queue button[data-pc]").first.get_attribute("data-pc"))
        pg.wait_for_selector("#fix:visible")
        pg.click("#approve")
        pg.wait_for_function("([n, m]) => document.querySelectorAll('#audit li').length > m || n === 0", arg=[n, n if n else 0])
        pg.wait_for_timeout(400)
    expect("0 failing" in pg.inner_text("#failing"), "failures remain")
    expect("halt" not in pg.inner_text("#rings") and "held" not in pg.inner_text("#rings"), "rings still held")
    phone_fits(pg)
    pg.screenshot(path=f"{out}/3-clear.png", full_page=True)
    pg.click("#reset")
    pg.wait_for_function("!document.querySelector('#failing').textContent.startsWith('0 ')")
    expect(not errs, f"page errors: {errs}")
    b.close()
print("WALK OK")

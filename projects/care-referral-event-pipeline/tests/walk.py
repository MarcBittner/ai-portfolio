"""Browser walk of the guided path: python tests/walk.py URL OUT.png [IP] [chromium flags]."""
import sys
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

url, shot = sys.argv[1], sys.argv[2]
ip = sys.argv[3] if len(sys.argv) > 3 else ""
flags = sys.argv[4:]
host = urlparse(url).hostname
args = flags + ([f"--host-resolver-rules=MAP {host} {ip}"] if ip else [])
with sync_playwright() as p:
    b = p.chromium.launch(args=args)
    pg = b.new_page(viewport={"width": 1200, "height": 900})
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("request", lambda r: print("req", r.url))
    pg.on("requestfailed", lambda r: print("requestfailed", r.url, r.failure))
    pg.on("console", lambda m: print("console", m.text))
    try:
        pg.goto(url, wait_until="domcontentloaded", timeout=30000)
    except Exception as exc:
        print("goto failed", type(exc).__name__, pg.url, pg.title(), pg.inner_text("body")[:300])
        raise
    pg.click("#go")
    pg.wait_for_function("document.querySelector('#result').innerText.includes('routed')")
    assert "[SSN]" in pg.inner_text("#log") and "078-05-1120" not in pg.inner_text("body")
    pg.click("#dup")
    pg.wait_for_function("document.querySelector('#result').innerText.includes('duplicate')")
    pg.click("#flt")
    pg.wait_for_function("document.querySelector('#log').innerText.includes('StageRetried')")
    pg.click("#replay")
    pg.wait_for_function("document.querySelector('#rep').innerText.length > 0")
    print(pg.inner_text("#rep"), "|", pg.inner_text("#metrics"))
    assert "match" in pg.inner_text("#rep") and not errors, errors
    pg.screenshot(path=shot, full_page=True)
    b.close()

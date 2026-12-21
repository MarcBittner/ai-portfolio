"""Browser walk of the guided path: python walk.py <url> <out.png> [ip]. Not collected by pytest."""

import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

url = sys.argv[1].rstrip("/")
out = Path(sys.argv[2])
ip = sys.argv[3] if len(sys.argv) > 3 else ""
host = urlparse(url).hostname
args = [f"--host-resolver-rules=MAP {host} {ip}", "--disable-quic"] if ip else []

with sync_playwright() as p:
    browser = p.chromium.launch(args=["--no-sandbox", *args])
    page = browser.new_page(viewport={"width": 1280, "height": 1000})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url + "/", wait_until="commit", timeout=60000)
    page.wait_for_selector("#guide tr:nth-child(2)", timeout=60000)
    page.click("#fill")
    page.wait_for_selector("#totals .tot")
    page.click("#doask")
    page.wait_for_selector("#askout .msg", timeout=90000)
    print("assistant:", page.inner_text("#askout")[:300])
    page.click("#doscan")
    page.wait_for_selector("#scanout .good")
    page.fill("#promo", "WELCOME5")
    page.dispatch_event("#promo", "change")
    page.wait_for_selector("#totals :text('WELCOME5')")
    page.click("#pay")
    page.wait_for_selector("#payout .good")
    first = page.inner_text("#payout")
    page.click("#again")
    page.wait_for_selector("#payout :text('no second charge')")
    print("checkout:", first)
    print("totals:", page.inner_text("#totals"))
    page.screenshot(path=str(out), full_page=True)
    assert not errors, errors
    browser.close()

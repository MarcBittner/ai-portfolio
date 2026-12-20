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


def shot(page, name):
    page.screenshot(path=str(out.with_name(name)), full_page=True)


with sync_playwright() as p:
    browser = p.chromium.launch(args=["--no-sandbox", *args])
    page = browser.new_page(viewport={"width": 1280, "height": 1000})
    page.goto(url + "/", wait_until="commit", timeout=60000)
    page.wait_for_selector("tr.pick", timeout=60000)
    page.click("tr.pick:has-text('session token') >> nth=0")
    page.wait_for_selector("#op")
    page.click("#op")
    page.wait_for_function("document.querySelector('#opout').textContent.length > 5 && document.querySelector('#opout').textContent != 'Asking…'", timeout=90000)
    print("second opinion:", page.inner_text("#opout"))
    page.fill("#who", "Sam")
    page.click("button[data-v=malicious]")
    page.wait_for_selector("#revout:has-text('Override stored')")
    print("review:", page.inner_text("#revout"))
    page.evaluate("document.querySelector('#thr').value=0.4;document.querySelector('#thr').dispatchEvent(new Event('input'))")
    page.wait_for_selector("#eval td:has-text('session token')")
    print("eval@0.4 shows a missed threat")
    shot(page, "investigate.png")
    page.click("nav button[data-t=rel]")
    page.wait_for_selector("#ready :text('fail')")
    page.select_option("#sc", "model_slow")
    page.click("#runrel")
    page.wait_for_selector("#relout :text('PAGE on-call')")
    page.select_option("#mit", "add_workers")
    page.click("#runrel")
    page.wait_for_selector("#relout :text('Still burning')")
    page.select_option("#mit", "failover_small_model")
    page.click("#runrel")
    page.wait_for_selector("#relout :text('Recovered')")
    shot(page, "readiness.png")
    page.click("nav button[data-t=cost]")
    page.wait_for_selector("#costout .big")
    print("cost:", page.inner_text("#costout")[:120].replace("\n", " "))
    shot(page, "cost.png")
    browser.close()

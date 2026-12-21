"""Browser walk of the guided path: python walk.py <url> <out.png> [ip]. Not collected by node --test."""

import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

url = sys.argv[1].rstrip("/")
out = Path(sys.argv[2])
ip = sys.argv[3] if len(sys.argv) > 3 else ""
host = urlparse(url).hostname
args = [f"--host-resolver-rules=MAP {host} {ip}"] if ip else []


def shot(page, name):
    page.screenshot(path=str(out.with_name(name)), full_page=True)


with sync_playwright() as p:
    browser = p.chromium.launch(args=["--no-sandbox", *args])
    page = browser.new_page(viewport={"width": 1280, "height": 1000})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url + "/", wait_until="commit", timeout=60000)
    page.wait_for_selector("text=Customer conversation")
    shot(page, "1-ask.png")
    page.click("text=2. Review queue")
    page.wait_for_selector("text=Agent proposal")
    page.click("text=A017")
    page.wait_for_selector("text=instruction aimed at the grader")
    page.click("text=Try to break the checks")
    page.wait_for_selector("text=Faithful proposal")
    print("attacks:", page.inner_text("table >> nth=1"))
    shot(page, "2-queue.png")
    page.click("button:text-is('3') >> nth=0")
    page.wait_for_selector("text=recorded: level 3")
    page.click("text=3. Term report")
    page.wait_for_selector("td:has-text('Evidence-based argument')")
    shot(page, "3-report.png")
    page.click("text=4. Did it work?")
    page.wait_for_selector("td:has-text('Scientific communication')")
    print("eval:", page.inner_text("table"))
    shot(page, "4-eval.png")
    assert not errors, errors
    browser.close()

#!/usr/bin/env python3
"""Clicks every visible action button on a demo page in order, so each guided request reaches the gateway
(and its request recorder). For demos without an ui-walk.py entry. Usage: prewarm-walk.py URL [URL ...]"""
import re
import sys
import sleeping

from playwright.sync_api import sync_playwright

SKIP = re.compile(r"reset|clear|delete|kill|export|download|copy|close|cancel", re.I)

with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--no-sandbox"])
    for url in sys.argv[1:]:
        if sleeping.url_is_sleeping(url):
            print(f"{url}: sleeping demo, left alone (WAKE_SLEEPING=1 to include)", flush=True)
            continue
        pg = b.new_page()
        pg.goto(url, timeout=60000)
        done = set()
        for _ in range(3):
            for label in [t.strip() for t in pg.locator("button:visible").all_inner_texts()]:
                if not label or label in done or SKIP.search(label):
                    continue
                done.add(label)
                try:
                    pg.locator("button:visible", has_text=label).first.click(timeout=8000)
                    pg.wait_for_load_state("networkidle", timeout=120000)
                    pg.wait_for_timeout(1500)
                except Exception as e:
                    print(f"  skip {label!r}: {str(e)[:60]}")
        print(f"{url}: clicked {len(done)}", flush=True)
        pg.close()
    b.close()

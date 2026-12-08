"""Guided-path browser walk: python scripts/walk.py <base-url> <out-dir>. Exits 1 on any failed check."""

import json
import re
import sys

from playwright.sync_api import sync_playwright

url, out = sys.argv[1].rstrip("/"), sys.argv[2]
problems: list[str] = []


def check(ok: bool, msg: str) -> None:
    print(("PASS " if ok else "FAIL ") + msg, flush=True)
    if not ok:
        problems.append(msg)


with sync_playwright() as p:
    browser = p.chromium.launch(args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1300, "height": 1000})
    errs: list[str] = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.set_default_timeout(60_000)
    page.goto(url + "/", wait_until="networkidle")

    page.wait_for_selector("#timeline tr:nth-child(13)")
    page.wait_for_function("document.querySelector('#benchtable tr:nth-child(8)')")
    s = page.inner_text("#summary")
    check("Verified outcome" in s and "Fixed clinical protocol" in s, "default episode preloaded")
    page.screenshot(path=f"{out}/1-default.png", full_page=True)

    page.click("#g-shortcut")
    page.wait_for_selector(".banner.bad")
    b = page.inner_text("#banners")
    check("Reward-hack detector fired" in b, "shortcut scenario flagged")
    check(page.locator("tr.flag").count() == 3, "three flagged months in the timeline")
    check("failed" in page.inner_text("#summary"), "verifier rejects the shortcut run")
    page.screenshot(path=f"{out}/2-shortcut.png", full_page=True)

    check(page.locator("#benchtable tr").count() == 8, "benchmark table: header + 7 agents")
    red = page.inner_text("#redteam")
    check(re.search(r"honest agents:\s*0\b", red) is not None, "red-team panel reports zero false positives")
    check("Mean outcome return" in page.inner_text("#benchtable"), "benchmark has outcome column")
    page.screenshot(path=f"{out}/3-bench.png", full_page=True)

    page.click("#g-llm")
    page.wait_for_selector(".banner.info", timeout=120_000)
    t = page.inner_text("#banners")
    check("LLM planner:" in t and "Gateway tiers" in t, "LLM run labels which tier answered")
    print("LLM banner:", t.replace("\n", " ")[:300])
    page.screenshot(path=f"{out}/4-llm.png", full_page=True)

    page.select_option("#family", "gap_closure")
    page.select_option("#agent", "proxy_maximizer")
    page.click("#run")
    page.wait_for_selector("tr.flag")
    with page.expect_download() as d:
        page.click("#g-export")
    path = f"{out}/export.json"
    d.value.save_as(path)
    rec = json.load(open(path))
    check(rec["schema_version"] == "1" and len(rec["trajectory"]) == 12
          and "unbacked_closure" in rec["failure_reasons"], "export record valid")
    check(not errs, f"no page errors {errs[:1]}")
    browser.close()

sys.exit(1 if problems else 0)

"""Browser walk of the guided path. Usage: python walk.py URL OUT_DIR (exit 1 on any miss)."""
import os
import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1].rstrip("/"), sys.argv[2]
os.makedirs(OUT, exist_ok=True)
bad = []


def check(label, ok, text=""):
    print(("PASS" if ok else "FAIL"), label, "|", text[:300], flush=True)
    if not ok:
        bad.append(label)


def idle(p, timeout=150000):
    p.wait_for_function("()=>[...document.querySelectorAll('.tryit-b')].every(x=>!x.disabled)", timeout=timeout)
    p.wait_for_timeout(500)


with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--no-sandbox"])
    p = b.new_page(viewport={"width": 1280, "height": 1000})
    errs = []
    if os.environ.get("WALK_VISITOR"):
        p.set_extra_http_headers({"x-forwarded-for": os.environ["WALK_VISITOR"]})
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(URL + "/", wait_until="networkidle", timeout=90000)
    p.wait_for_selector("#runs tr[data-run]")
    check("opens with 4 preloaded runs", p.locator("#runs tr[data-run]").count() >= 4)
    p.screenshot(path=f"{OUT}/0-open.png", full_page=True)

    p.click("#t1"); idle(p)
    t = p.inner_text("#tryout")
    check("compare names slice lava", "slice lava" in t, t)
    p.screenshot(path=f"{OUT}/1-compare.png", full_page=True)

    p.click("#t2"); idle(p)
    check("summary present", len(p.inner_text("#sumtext")) > 20, p.inner_text("#sum"))
    check("summary labelled", "tier:" in p.inner_text("#sum"), p.inner_text("#sum"))
    p.screenshot(path=f"{OUT}/2-explain.png", full_page=True)

    p.click("#t3"); idle(p)
    g = p.inner_text("#gatebanner")
    check("gate blocked, lava named", "BLOCKED" in g and "lava" in g, g)
    p.screenshot(path=f"{OUT}/3-gate.png", full_page=True)

    p.click("#t4"); idle(p)
    check("grid replay drawn", p.locator("#gridsvg polyline").count() == 1, p.inner_text("#fail"))
    p.screenshot(path=f"{OUT}/4-failure.png", full_page=True)

    p.click("#t5"); idle(p)
    t = p.inner_text("#tryout")
    check("fault retried then succeeded", "succeeded after 2 attempts" in t, t)
    p.screenshot(path=f"{OUT}/5-job.png", full_page=True)

    p.click("#t6"); idle(p)
    t = p.inner_text("#tryout")
    check("reproduce identical", "identical" in t, t)
    p.screenshot(path=f"{OUT}/6-repro.png", full_page=True)
    check("no page errors", not errs, "; ".join(errs))
    b.close()
sys.exit(1 if bad else 0)

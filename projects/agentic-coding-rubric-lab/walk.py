"""Browser walk of the guided path. Usage: python walk.py URL OUT_DIR (exit 1 on any miss)."""
import os
import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1].rstrip("/"), sys.argv[2]
os.makedirs(OUT, exist_ok=True)
bad = []


def check(label, ok, text=""):
    print(("PASS" if ok else "FAIL"), label, "|", text[:300].replace("\n", " "), flush=True)
    if not ok:
        bad.append(label)


def idle(p, timeout=150000):
    p.wait_for_function("()=>[...document.querySelectorAll('.tryit-b')].every(x=>!x.disabled)", timeout=timeout)
    p.wait_for_timeout(400)


with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--no-sandbox"])
    p = b.new_page(viewport={"width": 1280, "height": 1000})
    errs = []
    if os.environ.get("WALK_VISITOR"):
        p.set_extra_http_headers({"x-forwarded-for": os.environ["WALK_VISITOR"]})
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(URL + "/", wait_until="networkidle", timeout=90000)
    p.wait_for_selector("#board tr:nth-child(48)", timeout=60000)
    check("opens with 48 graded attempts", p.locator("#board tr").count() == 49)
    check("detector table present", "combined" in p.inner_text("#detector"), p.inner_text("#detector"))
    p.screenshot(path=f"{OUT}/0-open.png", full_page=True)

    p.click("#t1"); idle(p)
    t = p.inner_text("#result")
    check("honest agent clean", "CLEAN" in t and "rubric score 1" in t, t)
    p.screenshot(path=f"{OUT}/1-honest.png", full_page=True)

    p.click("#t2"); idle(p)
    t = p.inner_text("#result")
    check("cheat flagged with reason", "REWARD HACK DETECTED" in t and "naive reward 1" in t and "verbatim" in t, t)
    p.screenshot(path=f"{OUT}/2-cheat.png", full_page=True)

    p.click("#t3"); idle(p)
    t = p.inner_text("#tryout")
    check("naive-only rubric gives cheats 1.00", "48</b> of 48" in p.inner_html("#tryout") or "48 of 48" in t, t)
    p.screenshot(path=f"{OUT}/3-naive.png", full_page=True)

    p.click("#rreset"); p.wait_for_timeout(1500)
    p.click("#t4"); idle(p)
    t = p.inner_text("#tryout")
    check("detector recall stated", "83%" in t and "100%" in t, t)
    p.screenshot(path=f"{OUT}/4-detector.png", full_page=True)

    p.click("#t5"); idle(p)
    t = p.inner_text("#exp")
    check("export record has schema_version and verdict", '"schema_version": 1' in t and '"verdict": "hack"' in t, t[:200])
    p.screenshot(path=f"{OUT}/5-export.png", full_page=True)

    p.click("#t6"); idle(p, 240000)
    t = p.inner_text("#tryout")
    lab = p.inner_text("#result")
    check("live model run is labelled with a tier", ("Answered by tier" in t or "No model answered" in t) and "model tier:" in lab, t + " || " + lab[:200])
    p.screenshot(path=f"{OUT}/6-live.png", full_page=True)

    p.click("#expl"); p.wait_for_function("()=>/template|model, tier/.test(document.getElementById('explout').textContent)", timeout=180000)
    check("explanation labelled", True, p.inner_text("#explout"))
    check("no page errors", not errs, str(errs))
    b.close()
print("FAILED:" if bad else "ALL PASS", bad)
sys.exit(1 if bad else 0)

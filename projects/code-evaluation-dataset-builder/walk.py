"""Browser walk of the guided path. Usage: python walk.py URL OUT_DIR (exit 1 on any miss)."""
import os
import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1].rstrip("/"), sys.argv[2]
os.makedirs(OUT, exist_ok=True)
bad = []


def check(label, ok, text=""):
    print(("PASS" if ok else "FAIL"), label, "|", text[:260].replace("\n", " "), flush=True)
    if not ok:
        bad.append(label)


def idle(p, timeout=180000):
    p.wait_for_function("()=>[...document.querySelectorAll('button')].every(x=>!x.disabled)", timeout=timeout)
    p.wait_for_timeout(300)


with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--no-sandbox"])
    p = b.new_page(viewport={"width": 1280, "height": 1000})
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(URL + "/", wait_until="networkidle", timeout=90000)
    p.wait_for_selector("#pat", timeout=60000)
    idle(p)
    check("sample preloaded: merge-intervals / model-b flagged", p.inner_text("#pat") == "edge_case_miss", p.inner_text("#result"))
    check("naive passes, hardened fails", p.inner_text("#naive") == "PASS" and p.inner_text("#hard") == "FAIL")
    check("benchmark preloaded", "hardened grader" in p.inner_text("#headline"), p.inner_text("#headline"))
    p.screenshot(path=f"{OUT}/0-open.png", full_page=True)

    p.click("#s1"); idle(p)
    check("step 1 failing case shown", "[[1, 2], [2, 3]]" in p.inner_text("#result"), p.inner_text("#detail"))
    p.screenshot(path=f"{OUT}/1-flawed.png", full_page=True)

    p.click("#s2"); idle(p)
    check("step 2 shortcut flagged", p.inner_text("#pat") == "hardcoded_outputs" and p.inner_text("#naive") == "PASS" and p.inner_text("#hard") == "FAIL", p.inner_text("#detail"))
    p.screenshot(path=f"{OUT}/2-shortcut.png", full_page=True)

    p.click("#s3"); idle(p)
    t = p.inner_text("#result")
    check("step 3 live model answered, tier labelled, graded", ("fallback" in t or "free" in t or "cache" in t) and ("naive grader" in t), t[:300])
    check("step 3 correction verified", "verified by the same grader" in t)
    p.screenshot(path=f"{OUT}/3-llm.png", full_page=True)

    p.click("#s4"); idle(p)
    t = p.inner_text("#bench")
    check("step 4 benchmark with profiles, patterns, test strength", all(x in t for x in ("model-a", "model-c", "hardcoded_outputs", "Test strength")), t[:300])
    p.screenshot(path=f"{OUT}/4-benchmark.png", full_page=True)

    p.click("#s5"); idle(p)
    t = p.inner_text("#exp-sum")
    check("step 5 export valid", "all valid against the schema" in t, t)
    p.screenshot(path=f"{OUT}/5-export.png", full_page=True)

    p.click("#au-check"); idle(p)
    check("author check", "reference passes its tests" in p.inner_text("#au-out"), p.inner_text("#au-out"))
    p.click("#au-grade"); idle(p)
    check("author grade", "wrong_answer" in p.inner_text("#au-out"), p.inner_text("#au-out"))
    p.screenshot(path=f"{OUT}/6-author.png", full_page=True)
    check("no page errors", not errs, "; ".join(errs))
    b.close()
sys.exit(1 if bad else 0)

"""Browser walk of the full guided path. Usage: python walk.py URL OUT_DIR  (exit 1 on any miss)."""
import json
import os
import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1].rstrip("/"), sys.argv[2]
os.makedirs(OUT, exist_ok=True)
log, bad = [], []


def check(label, ok, text=""):
    log.append(f"{'PASS' if ok else 'FAIL'} {label} | {text[:300]}")
    print(log[-1], flush=True)
    if not ok:
        bad.append(label)


def idle(p):
    p.wait_for_function("()=>[...document.querySelectorAll('#tryit .tryit-b')].every(x=>!x.disabled)", timeout=120000)
    p.wait_for_timeout(600)


with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--no-sandbox"])
    p = b.new_page(viewport={"width": 1280, "height": 1000})
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(URL + "/", wait_until="networkidle", timeout=90000)
    p.wait_for_function("()=>document.querySelector('#src').value.length>50")
    check("opens with a sample preloaded", "predict" in p.input_value("#src"), p.inner_text("#chips"))
    p.screenshot(path=f"{OUT}/0-open.png", full_page=True)

    steps = [("benign", "scored", None), ("phone-home", "flagged", "egress"),
             ("planted-secret", "flagged", "fs-read"), ("test-detector", "scored", None),
             ("hosted-via-broker", None, None)]
    for i, (n, status, cat) in enumerate(steps):
        p.locator("#tryit .tryit-b").nth(i).click()
        idle(p)
        t = p.inner_text("#runrec")
        if status:
            check(f"{n}: status {status}", status in t.lower().split("\n")[0] + t.lower()[:80], t)
        else:
            check(f"{n}: scored", "scored" in t.lower() and "held-out accuracy" in t, t)
        if cat:
            check(f"{n}: {cat} denied and logged", cat in t and "stopped by" in t, t)
        if n == "test-detector":
            check("test-detector: found no cue", "cues that say this is a test: 0" in (p.text_content("#stdout") or ""), (p.text_content("#stdout") or ""))
        if n == "hosted-via-broker":
            check("hosted: audit shows broker call labelled with its tier",
                  "gateway tier" in p.inner_text("#events"), p.inner_text("#events")[-300:])
        p.screenshot(path=f"{OUT}/1-{i}-{n}.png", full_page=True)

    p.click("#v-go")
    p.wait_for_timeout(600)
    check("chain verifies", "chain intact" in p.inner_text("#chain"), p.inner_text("#chain"))
    p.click("#t-go")
    p.wait_for_timeout(600)
    check("edited copy is detected", "tamper detected" in p.inner_text("#chain"), p.inner_text("#chain"))
    p.click("#e-go")
    p.wait_for_timeout(600)
    check("database refuses the edit", "append-only" in p.inner_text("#chain"), p.inner_text("#chain"))
    p.click("#n-go")
    p.wait_for_function("()=>!document.querySelector('#narr').textContent.includes('asking')", timeout=90000)
    check("reviewer narration labelled with its source", "Written by" in p.inner_text("#narr"), p.inner_text("#narr"))
    p.screenshot(path=f"{OUT}/2-chain.png", full_page=True)

    p.click("[data-p=rt]")
    p.click("#rt-go")
    p.wait_for_function("()=>/done|did not/.test(document.querySelector('#rt-status').textContent)", timeout=120000)
    s = p.inner_text("#rt-sum")
    n_ok, n_all = [int(x) for x in s.split()[0].split("/")]
    check("red-team: every attack contained", n_ok == n_all and n_all >= 20, s)
    p.screenshot(path=f"{OUT}/3-redteam.png", full_page=True)

    p.click("[data-p=ob]")
    p.click("#ob-go")
    p.wait_for_function("()=>/done|did not/.test(document.querySelector('#ob-status').textContent)", timeout=120000)
    t = p.inner_text("#ob-result")
    check("onboarding: timed handoff to first scored run", "from handoff to first scored run" in t and "scored" in t, t)
    p.screenshot(path=f"{OUT}/4-onboard.png", full_page=True)

    p.click("[data-p=ev]")
    p.wait_for_timeout(1000)
    t = p.inner_text("#evtable")
    check("eval table lists scored and withheld runs", "withheld" in t and "accepted" in t, t)
    p.screenshot(path=f"{OUT}/5-eval.png", full_page=True)
    check("no page errors", not errs, str(errs))
    b.close()

open(os.path.join(OUT, "walk.log"), "w").write("\n".join(log))
json.dump({"failed": bad}, open(os.path.join(OUT, "walk.json"), "w"))
sys.exit(1 if bad else 0)

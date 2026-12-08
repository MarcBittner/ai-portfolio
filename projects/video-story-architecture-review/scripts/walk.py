"""Browser walk of the guided path. Usage: walk.py URL OUTDIR (needs playwright)."""
import os
import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
log = []
IDLE = "()=>[...document.querySelectorAll('#tryit .tryit-b')].every(x=>!x.disabled)"


def need(cond, msg):
    if not cond:
        raise SystemExit("WALK FAILED: " + msg)


with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1400, "height": 1100})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL + "/", wait_until="networkidle")
    pg.screenshot(path=f"{OUT}/0-open.png")
    btn = pg.locator("#tryit .tryit-b")

    btn.nth(0).click()
    pg.wait_for_function(IDLE)
    pg.wait_for_timeout(400)
    pg.screenshot(path=f"{OUT}/1-facts.png", full_page=True)
    t = pg.inner_text("#terms")
    need("30 weeks" in t and "NOT FOUND" in t and "$0.40/min" in t, "facts table")
    need("rotated 90" in pg.inner_text("#vhead") and pg.locator("#hl").count() == 1, "scan page + highlight")
    log.append(("facts", pg.inner_text("#sumline"), pg.inner_text("#vhead")))

    btn.nth(1).click()
    pg.wait_for_function(IDLE)
    pg.wait_for_timeout(400)
    pg.screenshot(path=f"{OUT}/2-advice.png", full_page=True)
    adv = pg.inner_text("#advice")
    need("4,139 stories" in adv and "buy, conditional" in adv and "short by 22" in adv, "advice content")
    need("do not sign as written" in adv and "GAP" in adv.upper(), "scorecard and privacy screen")
    pg.fill("#stories", "3000")
    pg.click("#recalc")
    pg.wait_for_function("()=>document.querySelector('#advice').innerText.toLowerCase().includes('6,000 stories a month')")
    need("build" in pg.inner_text("#advice").lower(), "recalculated recommendation")
    pg.screenshot(path=f"{OUT}/2b-advice-recalc.png", full_page=True)
    log.append(("advice", adv[:700]))

    btn.nth(2).click()
    pg.wait_for_function(IDLE)
    pg.wait_for_timeout(400)
    pg.screenshot(path=f"{OUT}/3-abstain.png", full_page=True)
    need("No answer given" in pg.inner_text("#askres"), "abstain")
    log.append(("ask", pg.inner_text("#askres")))
    pg.click("#qchips button >> nth=0")
    pg.wait_for_timeout(800)
    need("$0.40/min" in pg.inner_text("#askres"), "answered question")
    pg.check("#usemodel")
    pg.click("#qchips button >> nth=1")
    pg.wait_for_function("()=>document.querySelector('#askres').innerText.includes('Model check:')", timeout=150000)
    mt = pg.inner_text("#askres")
    need("12 cameras" in mt, "model-checked answer")
    log.append(("ask-model", mt))
    pg.screenshot(path=f"{OUT}/3c-ask-model.png", full_page=True)
    pg.uncheck("#usemodel")

    pg.click("#tabs button[data-t=queue]")
    pg.wait_for_timeout(800)
    item = pg.locator('.item[data-k="agency_price"]')
    item.locator(".cv").fill("$175,000")
    item.locator(".cd").select_option("D5")
    item.locator(".cp").fill("1")
    item.locator('button[data-a="correct"]').click()
    pg.wait_for_timeout(1200)
    need("$175,000" in pg.inner_text("#queue") and "intact" in pg.inner_text("#chain").lower(), "correction logged")
    log.append(("queue", pg.inner_text("#queue")[:400], pg.inner_text("#chain"), pg.inner_text("#audit")))
    pg.screenshot(path=f"{OUT}/4-corrected.png", full_page=True)

    pg.click("#tabs button[data-t=advice]")
    pg.wait_for_timeout(800)
    need("$175,000 is within" in pg.inner_text("#advice"), "correction changes the scorecard")

    pg.click("#tabs button[data-t=memo]")
    pg.check("#memomodel")
    pg.click("#memobtn")
    pg.wait_for_function("()=>document.querySelector('#memo').innerText.includes('Summary source:')", timeout=150000)
    mm = pg.inner_text("#memo")
    need("Summary source:" in mm and "open questions" in mm.lower(), "memo")
    log.append(("memo", mm[:900]))
    pg.screenshot(path=f"{OUT}/5-memo.png", full_page=True)

    btn.nth(3).click()
    pg.wait_for_function(IDLE)
    pg.wait_for_timeout(400)
    need("PASS" in pg.inner_text("#evalres"), "eval gate pass")
    log.append(("eval", pg.inner_text("#evalres")))
    pg.screenshot(path=f"{OUT}/6-eval.png", full_page=True)
    pg.click("#vchips button[data-v=no_ocr_repair]")
    pg.wait_for_timeout(600)
    need("BLOCKED" in pg.inner_text("#evalres"), "broken variant blocked")
    pg.screenshot(path=f"{OUT}/7-eval-broken.png", full_page=True)
    need(not errs, f"page errors {errs}")
    b.close()
for entry in log:
    print(entry, "\n")
print("WALK OK")

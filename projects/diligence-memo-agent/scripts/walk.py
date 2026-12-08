"""Browser walk of the guided path. Usage: walk.py URL OUTDIR (needs playwright)."""
import os
import sys
from playwright.sync_api import sync_playwright
URL = sys.argv[1]; OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)
log = []


def need(cond, msg):
    if not cond:
        raise SystemExit("WALK FAILED: " + msg)


with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1400, "height": 1000})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL + "/", wait_until="networkidle")
    pg.screenshot(path=f"{OUT}/0-open.png")
    btn = pg.locator("#tryit .tryit-b")
    btn.nth(0).click(); pg.wait_for_function("()=>[...document.querySelectorAll('#tryit .tryit-b')].every(x=>!x.disabled)")
    pg.wait_for_timeout(400); pg.screenshot(path=f"{OUT}/1-extract.png", full_page=True)
    t = pg.inner_text("#terms")
    log.append(("terms", t[:600], pg.inner_text("#vhead"), pg.inner_text("#sumline")))
    need("$1,010" in t and "NOT FOUND" in t and "$925" in t, "extract table")
    need("rotated 90" in pg.inner_text("#vhead") and pg.locator("#hl").count() == 1, "scan page + highlight")
    btn.nth(1).click(); pg.wait_for_function("()=>[...document.querySelectorAll('#tryit .tryit-b')].every(x=>!x.disabled)")
    pg.wait_for_timeout(400); pg.screenshot(path=f"{OUT}/2-ask.png", full_page=True)
    need("No answer given" in pg.inner_text("#askres"), "abstain")
    log.append(("ask", pg.inner_text("#askres")))
    pg.click("#qchips button >> nth=0"); pg.wait_for_timeout(800)
    need("$1,010" in pg.inner_text("#askres"), "answered question")
    log.append(("ask1", pg.inner_text("#askres"))); pg.screenshot(path=f"{OUT}/2b-ask-answered.png", full_page=True)
    pg.check("#usemodel"); pg.click("#qchips button >> nth=1")
    pg.wait_for_function("()=>document.querySelector('#askres').innerText.includes('Model check:')", timeout=120000)
    mt = pg.inner_text("#askres")
    need("120 MW" in mt and "Model check:" in mt, "model-checked answer")
    log.append(("ask-model", mt)); pg.screenshot(path=f"{OUT}/2c-ask-model.png", full_page=True)
    pg.uncheck("#usemodel")
    pg.click("#tabs button[data-t=queue]"); pg.wait_for_timeout(800)
    pg.screenshot(path=f"{OUT}/3-queue.png", full_page=True)
    item = pg.locator('.item[data-k="lease_term"]')
    item.locator(".cv").fill("45 years"); item.locator(".cd").select_option("D3"); item.locator(".cp").fill("1")
    item.locator('button[data-a="correct"]').click(); pg.wait_for_timeout(1200)
    need("45 years" in pg.inner_text("#queue") and "intact" in pg.inner_text("#chain").lower(), "correction logged")
    log.append(("queue", pg.inner_text("#queue")[:500], pg.inner_text("#chain"), pg.inner_text("#audit")))
    pg.screenshot(path=f"{OUT}/4-corrected.png", full_page=True)
    pg.click("#tabs button[data-t=memo]"); pg.click("#memobtn"); pg.wait_for_timeout(800)
    need("45 years" in pg.inner_text("#memo") and "NOT FOUND" in pg.inner_text("#memo"), "memo")
    log.append(("memo", pg.inner_text("#memo")[:900])); pg.screenshot(path=f"{OUT}/5-memo.png", full_page=True)
    btn.nth(2).click(); pg.wait_for_function("()=>[...document.querySelectorAll('#tryit .tryit-b')].every(x=>!x.disabled)")
    pg.wait_for_timeout(400)
    need("PASS" in pg.inner_text("#evalres"), "eval gate pass")
    log.append(("eval", pg.inner_text("#evalres"))); pg.screenshot(path=f"{OUT}/6-eval.png", full_page=True)
    pg.click('#vchips button[data-v=no_ocr_repair]'); pg.wait_for_timeout(600)
    need("BLOCKED" in pg.inner_text("#evalres"), "broken variant blocked")
    log.append(("eval-broken", pg.inner_text("#evalres"))); pg.screenshot(path=f"{OUT}/7-eval-broken.png", full_page=True)
    need(not errs, f"page errors {errs}")
    b.close()
for entry in log:
    print(entry, "\n")
print("WALK OK")

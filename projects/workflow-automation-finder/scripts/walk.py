"""Browser walk of the guided path; saves a screenshot per stage. Usage: walk.py <base-url> <out-dir>"""
import sys
from playwright.sync_api import sync_playwright
base, out = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1200, "height": 1000})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(base); pg.wait_for_selector("#customers button"); pg.wait_for_selector("#p-eval table", state="attached")
    pg.screenshot(path=f"{out}/0-open.png")
    def stage(name, wait):
        pg.click(f'#stages button[data-stage="{name}"]'); pg.wait_for_selector(wait, timeout=60000, state="attached")
        pg.wait_for_function("!document.querySelector('#stages button').disabled")
    stage("analyze", "#p-plan table"); pg.screenshot(path=f"{out}/1-analyze.png")
    if pg.evaluate("window.gateway"):
        pg.wait_for_function("!document.querySelector('#model').textContent.startsWith('Asking')", timeout=90000)
        print("model slot:", pg.inner_text("#model")); pg.screenshot(path=f"{out}/1b-model.png")
    stage("generate", "#p-artifact .pill"); pg.screenshot(path=f"{out}/2-generate.png")
    print("clean:", pg.inner_text("#p-artifact .row"))
    pg.click('#customers button[data-c="ridgeback"]')
    stage("generate", "#p-artifact .pill"); print("broken:", pg.inner_text("#p-artifact .row"))
    stage("diagnose", "#p-validation >> text=Diagnosis"); pg.screenshot(path=f"{out}/3-diagnose.png", full_page=True)
    print(pg.inner_text("#p-validation")[-600:])
    stage("payoff", "#p-payoff .bars"); pg.screenshot(path=f"{out}/4-payoff.png", full_page=True)
    print(pg.inner_text("#p-payoff"))
    pg.click('#tabs button[data-tab="eval"]'); pg.screenshot(path=f"{out}/5-eval.png", full_page=True)
    pg.click('#tabs button[data-tab="connect"]'); pg.screenshot(path=f"{out}/6-connect.png")
    print("pageerrors:", errs); b.close()

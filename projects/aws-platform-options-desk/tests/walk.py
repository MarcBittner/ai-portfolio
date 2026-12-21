import sys

from playwright.sync_api import sync_playwright

URL, OUT = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1300, "height": 1000})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    pg.wait_for_selector("text=Recommended")
    assert "Excluded: fails multi-az" in pg.inner_text("#res")
    print(pg.inner_text("#res"))
    first = pg.inner_text("#res tr:nth-child(2) td")
    pg.eval_on_selector("#w-portability", "e=>{e.value=100;e.dispatchEvent(new Event('input'));e.dispatchEvent(new Event('change'))}")
    pg.wait_for_function("document.querySelector('#v-portability').textContent==='100'")
    pg.wait_for_timeout(1000)
    print(pg.inner_text("#res"), "\nSENS", pg.inner_text("#sens"))
    pg.click("#sum")
    pg.wait_for_function("document.getElementById('slabel').textContent.length>0", timeout=60000)
    print("SUMMARY", pg.inner_text("#stext"), "//", pg.inner_text("#slabel"))
    pg.select_option("#dec", "ai-enablement")
    pg.wait_for_selector("text=Excluded: fails hipaa, no-train")
    pg.click("#t-rd")
    pg.wait_for_selector("#cards .card")
    pg.click("#cards .card:nth-child(1) button")
    pg.wait_for_selector("text=Blocked")
    print(pg.inner_text("#cards .card:nth-child(1)"))
    pg.screenshot(path=OUT, full_page=True)
    assert not errs, errs
    b.close()

from playwright.sync_api import sync_playwright
U="https://exp-security-privacy-program-desk.demo.tanglement.ai/"
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={"width":1300,"height":900}); pg.goto(U)
    pg.wait_for_selector("#portfolio tr.click"); pg.screenshot(path="1-inventory.png")
    pg.click("tr.click[data-id=agent-assistant]"); pg.wait_for_selector("#register table"); 
    btn=pg.locator("button[data-m='agent-assistant:PR-07']"); btn.click()
    print("err1:",pg.locator("#e-agent-assistant_PR-07").inner_text())
    pg.fill("[data-n='agent-assistant:PR-07']","gateway redaction test in release 9"); btn.click()
    pg.screenshot(path="2-register.png")
    pg.click("nav button[data-i='2']"); pg.select_option("#v-pick","agent-assistant"); pg.click("#v-go"); pg.wait_for_selector("#v-dec")
    print("vendor:",pg.inner_text("#v-dec")); pg.screenshot(path="3-vendor.png")
    pg.click("nav button[data-i='3']"); pg.click("#rd-sample"); pg.click("#rd-go"); pg.wait_for_selector("#rd-text")
    print("redact:",pg.inner_text("#rd-out")[:300]); pg.screenshot(path="4-redact.png")
    pg.click("nav button[data-i='4']"); pg.select_option("#pia-app","call-transcriber"); pg.click("#pia-go"); pg.wait_for_function("document.querySelector('#pia-out').textContent.startsWith('# Privacy')")
    pg.click("nav button[data-i='5']"); pg.click("#st-go"); pg.wait_for_selector("#st-out .rag"); print("status:",pg.inner_text("#st-out")[:200]); pg.screenshot(path="5-status.png")
    b.close()

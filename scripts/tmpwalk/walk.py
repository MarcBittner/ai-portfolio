import sys
from playwright.sync_api import sync_playwright
U="https://domain-feed-ingest-validator-demo.tanglement.ai"
O="out/"
with sync_playwright() as p:
    import os; os.makedirs("out",exist_ok=True); b=p.chromium.launch(); pg=b.new_page(viewport={"width":1100,"height":1400}); pg.goto(U)
    pg.get_by_role("button",name="Validate").nth(1).click(); pg.wait_for_selector("#verdict"); print(pg.inner_text("#verdict"))
    pg.get_by_role("button",name="Validate").nth(0).click(); pg.wait_for_timeout(500); print(pg.inner_text("#verdict"))
    pg.click("#pub"); pg.wait_for_timeout(500); pg.click("#crash"); pg.wait_for_timeout(800); print(pg.inner_text("#msg"))
    pg.click("#cons"); pg.wait_for_timeout(800); print(pg.inner_text("#msg"))
    pg.fill("#q","192.0.2.1"); pg.click("#go"); pg.wait_for_timeout(500)
    pg.screenshot(path=O+"full.png",full_page=True); b.close()
# t2

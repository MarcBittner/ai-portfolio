import sys
from playwright.sync_api import sync_playwright
host = "ai-soc-investigation-board-demo.tanglement.ai"; ip = sys.argv[3]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--no-sandbox", f"--host-resolver-rules=MAP {host} {ip}", "--disable-quic"]); pg = b.new_page(viewport={"width": 1280, "height": 1000})
    pg.on("requestfailed", lambda r: print("FAILED", r.url, r.failure)); pg.on("response", lambda r: print("RESP", r.status, r.url)); pg.on("console", lambda m: print("CONSOLE", m.text)); pg.on("pageerror", lambda e: print("PAGEERR", e))
    for wu in ("commit", "domcontentloaded"):
        try: pg.goto(f"https://{host}/", timeout=20000, wait_until=wu); print("OK", wu, len(pg.content()))
        except Exception as e: print("ERR", wu, str(e)[:100])
    b.close()

import sys
from playwright.sync_api import sync_playwright
host="ai-soc-investigation-board-demo.tanglement.ai"; ip=sys.argv[1]
with sync_playwright() as p:
    for extra in ([], ["--disable-quic"], ["--disable-features=EncryptedClientHello,UseDnsHttpsSvcb", "--disable-quic"]):
        b=p.chromium.launch(args=["--no-sandbox",f"--host-resolver-rules=MAP {host} {ip}",*extra]); pg=b.new_page()
        pg.on("requestfailed",lambda r:print("FAILED",r.url,r.failure)); pg.on("response",lambda r:print("RESP",r.status,r.url))
        try: pg.goto(f"https://{host}/health",timeout=15000); print(extra,"OK",pg.inner_text("body"))
        except Exception as e: print(extra,"ERR",str(e)[:150])
        b.close()

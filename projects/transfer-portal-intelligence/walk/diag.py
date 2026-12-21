import os, subprocess, time
from playwright.sync_api import sync_playwright
URLS = ["https://transfer-portal-intelligence-demo.tanglement.dev/", "https://squad-change-board-demo.tanglement.dev/", "https://example.com/"]
print({k: v for k, v in os.environ.items() if "proxy" in k.lower()}, flush=True)
for u in URLS:
    for v in ("-4", "-6"):
        print("curl", v, u, subprocess.run(["curl", v, "-s", "-m", "15", "-o", "/dev/null", "-w", "%{http_code} %{time_total} %{remote_ip} h%{http_version}", u], capture_output=True, text=True).stdout, flush=True)
for label, args in [("default", []), ("noquic", ["--disable-quic"]), ("noquic-noh2", ["--disable-quic", "--disable-http2"]), ("noproxy", ["--no-proxy-server"]), ("no-async-dns", ["--disable-features=AsyncDns,UseDnsHttpsSvcb,EncryptedClientHello"])]:
    with sync_playwright() as p:
        b = p.chromium.launch(args=args)
        for u in URLS:
            g = b.new_page(); ev = []
            g.on("requestfailed", lambda r: ev.append("FAIL " + r.url[-50:] + " " + str(r.failure)))
            t = time.time()
            try:
                r = g.goto(u, wait_until="domcontentloaded", timeout=12000); print(label, u, r.status, int((time.time() - t) * 1000), "ms", flush=True)
            except Exception as e:
                print(label, u, "ERR", str(e)[:90].replace("\n", " "), ev[:3], flush=True)
            g.close()
        b.close()

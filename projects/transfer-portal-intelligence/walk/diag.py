import sys, time
from playwright.sync_api import sync_playwright
U = sys.argv[1]
for label, args in [("default", []), ("noquic", ["--disable-quic", "--disable-http2"]), ("noproxy", ["--no-proxy-server"])]:
    with sync_playwright() as p:
        b = p.chromium.launch(args=args); g = b.new_page(); ev = []
        g.on('request', lambda r: ev.append('req ' + r.url[-60:])); g.on('requestfailed', lambda r: ev.append('FAIL ' + r.url[-60:] + ' ' + str(r.failure)))
        g.on('response', lambda r: ev.append(f'{r.status} ' + r.url[-60:]))
        t = time.time()
        try:
            g.goto(U, wait_until='commit', timeout=20000); print(label, 'commit ms', int((time.time() - t) * 1000))
            g.wait_for_load_state('load', timeout=20000); print(label, 'load ms', int((time.time() - t) * 1000))
        except Exception as e:
            print(label, 'ERR', str(e)[:120])
        print(label, ev[:14]); b.close()

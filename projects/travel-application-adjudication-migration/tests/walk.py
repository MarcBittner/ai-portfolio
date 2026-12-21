import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1]
OUT = sys.argv[2]
with sync_playwright() as p:
    host = URL.split("/")[2]
    extra = sys.argv[4:]
    rules = [f"--host-resolver-rules=MAP {host} {sys.argv[3]}"] if len(sys.argv) > 3 and sys.argv[3] else []
    b = p.chromium.launch(args=["--no-sandbox", *extra, *rules])
    pg = b.new_page(viewport={"width": 1100, "height": 1400})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="domcontentloaded", timeout=45000)
    for i in ["b1", "b2", "b2b", "b3a", "b3b", "b3c", "b4a", "b4b", "b5a", "b5b"]:
        pg.click("#" + i)
        pg.wait_for_timeout(800)
    for o in ["o1", "o2", "o3", "o4", "o5a", "o5b"]:
        t = pg.inner_text("#" + o)
        print(o, len(t), t[:140].replace("\n", " "))
        assert t.strip(), o
    pg.screenshot(path=OUT, full_page=True)
    assert not errs, errs
    b.close()

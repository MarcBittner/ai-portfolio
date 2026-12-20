import sys

from playwright.sync_api import sync_playwright

url = sys.argv[1]
ip = sys.argv[2] if len(sys.argv) > 2 else ""
host = url.split("//")[1].split("/")[0]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--disable-quic", "--disable-ipv6"] + ([f"--host-resolver-rules=MAP {host} {ip}"] if ip else []))
    pg = b.new_page(viewport={"width": 1100, "height": 1500})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(url, wait_until="load", timeout=60000)
    pg.wait_for_selector("#relo table")
    pg.screenshot(path="walk-1-spike.png", full_page=True)
    pg.click("text=Morning spike, degradation modes on")
    pg.wait_for_function("document.querySelector('#relo').innerText.includes('meets')")
    pg.click("text=Gate: Easy queries")
    pg.wait_for_selector("#evo table")
    pg.click("text=Cost: Easy queries")
    pg.wait_for_selector("#co table")
    pg.click("#shgo")
    pg.wait_for_selector("#sho table")
    pg.screenshot(path="walk-2-all.png", full_page=True)
    print(pg.inner_text("#relo"), pg.inner_text("#evo")[:400], pg.inner_text("#sho"), sep="\n---\n")
    assert not errs, errs
    b.close()

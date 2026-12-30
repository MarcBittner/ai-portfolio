import base64, json, time, urllib.request
from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:18473"
for _ in range(60):
    try:
        urllib.request.urlopen(URL + "/health", timeout=2)
        break
    except OSError:
        time.sleep(1)
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h in ((1280, 900),):
        page = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=0.5)
        errors, seen = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        page.goto(URL)
        page.wait_for_selector("#r-installApp")

        def shot(name, full=False):
            data = page.screenshot(type="jpeg", quality=40, full_page=full)
            print(f"SHOT {w}-{name} {base64.b64encode(data).decode()}")

        shot("start")
        page.click("#starttour")
        for i in range(5):
            page.wait_for_timeout(700)
            seen.append([page.inner_text("#tourtext")[:8], page.inner_text("#summary")])
            if i in (1, 3, 4): shot(f"tour{i + 1}")
            page.click("#next")
        wide = page.evaluate("document.documentElement.scrollWidth")
        page.click("text=Ask about everything")
        page.click("#run")
        page.wait_for_function("document.querySelector('#summary').textContent.includes('good')")
        strict = page.inner_text("#summary")
        page.click("text=agent_actions.te")
        page.check("#t-locked")
        page.click("#try")
        page.wait_for_selector("#trace ol")
        shot("after")
        print("WALK", json.dumps({"width": w, "scrollWidth": wide, "errors": errors, "tour": seen, "strict": strict,
                                  "tourHidden": not page.is_visible("#tour"), "trace": page.inner_text("#trace"),
                                  "file": page.inner_text("#file")[:60]}))
        page.close()
    b.close()

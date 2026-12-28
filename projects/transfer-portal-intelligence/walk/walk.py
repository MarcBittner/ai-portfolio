"""walk.py BASE PART [OUT]: every menu item in both sports at both widths (PART pages), every guided path by its Next button (PART paths), the rehearsed things (PART rehearsed). Pictures go to the third argument."""
import sys, time, os, re
from playwright.sync_api import sync_playwright
U, part = sys.argv[1].rstrip("/"), sys.argv[2]; O = sys.argv[3] if len(sys.argv) > 3 else "walk-out"; os.makedirs(O, exist_ok=True); bad = 0
P = ["/", "/coach", "/coach/search", "/coach/lists", "/coach/feed", "/coach/board", "/coach/messages", "/coach/review", "/coach/teams", "/coach/needs", "/coach/moving-up", "/coach/trends", "/data", "/gm", "/gm/plan", "/gm/pay-ranges", "/gm/privacy",
     "/agency", "/agency/needs", "/agency/messages", "/agency/share", "/player", "/player/film", "/player/school", "/player/privacy", "/player/interest", "/player/agent", "/player/market", "/players/a0121", "/players/a0128", "/players/fb-5076098"]
def page(b, w):
    c = b.new_context(viewport={"width": w, "height": 900 if w > 600 else 844}); c.route(re.compile("cloudflareinsights|beacon"), lambda r: r.abort()); g = c.new_page(); g.errs = []
    g.on("console", lambda m: g.errs.append(m.text[:200]) if m.type == "error" and "_next/hmr" not in m.text and "beacon" not in m.location.get("url", "") else None)
    g.on("pageerror", lambda e: g.errs.append("PAGEERROR " + str(e)[:200])); g.on("response", lambda r: g.errs.append(f"{r.status} {r.url}") if r.status >= 400 else None); return c, g
def load(g, u):
    t = time.time(); g.goto(u, wait_until="load"); return time.time() - t
def check(g, name, t, w):
    global bad
    s = g.inner_text("body"); f = [x for x in ("undefined", "NaN", "[object", "This page could not be found", "Application error") if x in s]
    if g.evaluate("document.documentElement.scrollWidth") > w: f.append("SIDEWAYS")
    if t > 2: f.append(f"SLOW {t:.1f}s")
    f += g.errs; g.errs = []; bad += bool(f); print("FAIL" if f else "ok  ", f"{t:.2f}s", name, f[:4] or "", flush=True); g.screenshot(path=f"{O}/{name}.png", full_page=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    if part.startswith("pages"):
        _, sport, w = part.split("-"); w = int(w); c, g = page(b, w); g.goto(U + "/", wait_until="load")
        for world in ("real", "sample"):
            c.add_cookies([{"name": "fh_ui", "value": f"sport%3D{sport}%26world%3D{world}", "url": U}])
            for x in (P if world == "real" else [q for q in P if q.startswith("/coach") and q not in ("/coach/messages", "/coach/review")]):
                t = min(load(g, U + x), 99)
                if t > 2: print("    again", x, f"{t:.1f}s"); t = load(g, U + x)
                g.wait_for_timeout(250); check(g, f"{sport[:2]}-{world}-{w}{x.replace('/', '_')}", t, w)
    if part.startswith("paths"):
        w = int(part.split("-")[1])
        for i in range(6):
            c, g = page(b, w); g.goto(U + "/", wait_until="load"); card = g.locator("button:has-text('Start, ')").nth(i); name = card.locator("span").first.inner_text(); n = int(re.search(r"Start, (\d)", card.inner_text()).group(1)); card.click()
            for k in range(1, n + 1):
                g.get_by_text(f"Step {k} of {n}").wait_for(timeout=15000); ok = True
                try: g.wait_for_selector('[data-tour-on="true"]', timeout=6000)
                except Exception: ok = False
                g.wait_for_timeout(900)
                if not ok: g.errs.append("NOTHING HIGHLIGHTED")
                check(g, f"path-{w}-{i + 1}-{k}", 0, w); g.screenshot(path=f"{O}/path-{w}-{i + 1}-{k}.png"); 
                if k < n: g.locator('[role=dialog] .btn-flag').first.click()
            g.get_by_text("Look around here").click(); g.wait_for_timeout(700); print("    left path:", name, g.url, "tour gone" if "tour=" not in g.url else "STILL ON"); c.close()
    if part == "rehearsed":
        c, g = page(b, 1440); g.goto(U + "/coach/search", wait_until="load"); g.locator("text=best available left tackle over 300 pounds").first.click(); g.wait_for_selector('[data-tour="answer"]', timeout=20000); g.wait_for_timeout(9000); print(g.locator('[data-tour="answer"]').inner_text()[:900]); check(g, "reh-search", 0, 1440)
        g.goto(U + "/coach/review", wait_until="load"); print("first case:", "Raslow" in g.locator('[data-tour="review-first"]').inner_text()); g.locator("button:has-text('Ask AI')").first.click(); g.wait_for_timeout(16000); print(g.locator('[data-tour="review-first"]').inner_text()[-1300:]); check(g, "reh-review", 0, 1440)
        d = g.locator(".clock").first.inner_text(); g.locator("button:has-text('Advance one day')").first.click(); g.wait_for_timeout(3500); print("clock", d, "->", g.locator(".clock").first.inner_text(), g.url); check(g, "reh-advance", 0, 1440)
        g.goto(U + "/coach", wait_until="load"); g.locator("button:has-text('Advance one day')").first.click(); g.wait_for_timeout(3500); print("from Today:", g.locator(".clock").first.inner_text(), g.url); check(g, "reh-advance2", 0, 1440)
    b.close()
print("FAILED" if bad else "ALL OK", bad); sys.exit(bool(bad))

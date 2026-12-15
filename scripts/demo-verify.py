#!/usr/bin/env python3
"""Boot-free browser walk of one running demo: python3 scripts/demo-verify.py <slug> <base-url> <outdir>.
Screens are clicked in order, each screenshotted; actions must change the page text; any page error, console
error, failed request or 'undefined'/'NaN' in the text fails the demo."""
import json, os, re, sys
from playwright.sync_api import sync_playwright

T = lambda s: ("screen", s)
A = lambda s: ("action", s)
O = lambda s: ("optional", s)
WALKS = {
    "third-chair-demo": [T("[data-t=health]"), A("#b-run"), T("[data-t=queue]"), T("[data-t=cases]"), O("#rep-all")],
    "shadeform-demo": [T("[data-tab=offers]"), A("#fit-go"), T("[data-tab=launch]"), A("#l-go"), T("[data-tab=reserved]"), A("#q-go"), T("[data-tab=fleet]")],
    "equipmentshare-demo": [T("#teams"), A("[data-team]"), A("[data-bad]"), A("#own-go"), A("#adopt"), ("goto", "/export")],
    "onechronos-demo": [T("[data-t=board]"), A("#stepBtn"), T("[data-t=flow]"), A("#planBtn"), A("#startBtn"), T("[data-t=evid]")],
    "cyble-demo": [T("[data-tab=brief]"), T("[data-tab=feed]"), A("[data-claim]"), T("[data-tab=cto]"), O("[data-sub=creds]"), O("[data-sub=findings]")],
    "luthor-demo": [T("#tab-queue"), A("tr.row"), T("#tab-review"), O("#submit"), T("#tab-legal"), O("#do-eval")],
    "pocketsuite-demo": [T("[data-tab=booking]"), A("#b-go"), A("#p-once"), A("#p-double"), T("[data-tab=webhooks]"), A("[data-chaos=duplicate]"), A("[data-chaos=out_of_order]"), T("[data-tab=risk]"), A("[data-payout]")],
    "julius-demo": [T("[data-tab=fleet]"), A("#b-burst"), A("#b-fail"), T("[data-tab=isolation]"), A("#p-go"), T("[data-tab=ops]"), A("#c-apply")],
}
BAD = re.compile(r"\bundefined\b|\bNaN\b|\[object Object\]|Traceback")

def main(slug, base, out):
    os.makedirs(out, exist_ok=True)
    res = {"slug": slug, "steps": [], "errors": [], "changed_actions": 0}
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1400, "height": 900})
        pg.on("pageerror", lambda e: res["errors"].append("pageerror: " + str(e)))
        pg.on("console", lambda m: m.type == "error" and "status of 409" not in m.text and res["errors"].append("console: " + m.text))
        pg.on("dialog", lambda d: d.accept(d.default_value))
        res["notes"] = []
        def resp(r):
            if r.status == 409: res["notes"].append(f"http 409 {r.url} (designed conflict)")
            elif r.status >= 400: res["errors"].append(f"http {r.status} {r.url}")
        pg.on("response", resp)
        pg.goto(base + "/", wait_until="networkidle")
        pg.wait_for_timeout(1500)
        i = 0
        def shot(name):
            nonlocal i
            i += 1
            f = f"{i:02d}-{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')}.png"
            pg.screenshot(path=os.path.join(out, f), full_page=True)
            return f
        txt = lambda: pg.inner_text("body")
        res["steps"].append({"step": "load /", "shot": shot("load"), "chars": len(txt())})
        for kind, sel in WALKS[slug]:
            if kind == "goto":
                pg.goto(base + sel, wait_until="networkidle"); pg.wait_for_timeout(1000)
                t = txt(); res["steps"].append({"step": "goto " + sel, "shot": shot("goto" + sel), "chars": len(t), "ok": len(t) > 200})
                continue
            loc = pg.locator(sel).first
            if loc.count() == 0 or not loc.is_visible():
                res["steps"].append({"step": f"{kind} {sel}", "ok": kind == "optional", "note": "not present"})
                continue
            before = txt()
            if loc.is_enabled():
                loc.click()
                pg.wait_for_timeout(2500 if "workflow" in slug or slug == "onechronos-demo" else 1200)
            after = txt()
            changed = after != before
            ok = len(after) > 200 if kind == "screen" else (changed or kind == "optional")
            if kind == "action" and changed: res["changed_actions"] += 1
            res["steps"].append({"step": f"{kind} {sel}", "ok": ok, "changed": changed, "chars": len(after), "shot": shot(sel)})
        bad = sorted(set(BAD.findall(txt())))
        if bad: res["errors"].append("bad text: " + ",".join(bad))
        b.close()
    res["pass"] = not res["errors"] and all(s.get("ok", True) for s in res["steps"]) and res["changed_actions"] >= 1
    json.dump(res, open(os.path.join(out, "result.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))
    return 0 if res["pass"] else 1

if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))

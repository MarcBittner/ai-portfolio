#!/usr/bin/env python3
"""Browser walk of one running demo: python3 scripts/demo-verify.py <slug> <base-url> <outdir>.
Screens are clicked in order, each screenshotted; actions must change the page text; any page error, console
error, failed request or 'undefined'/'NaN' in the text fails the demo.
Steps come from projects/<slug>/verify-walk.json when present ({"company": ..., "wait_ms": N, "steps":
[{"kind": "screen|action|optional", "selector": ...} | {"kind": "goto", "path": ...}]}), else from WALKS.
A verify-walk.json demo must also show the D9 affiliation line and no fallback/qwen/small model text."""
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
    "endpoint-diagnosis-grounding-gate": [T("#ask"), A("#go"), A("#pw"), A("#ghost"), T("#gate"), T("#evalsec")],
    "julius-demo": [T("[data-tab=fleet]"), T("[data-tab=isolation]"), A("#p-go"), T("[data-tab=ops]"), A("#c-apply"), T("[data-tab=fleet]"), A("#b-burst"), A("#b-fail"), T("[data-tab=ops]")],
}
BAD = re.compile(r"\bundefined\b|\bNaN\b|\[object Object\]|Traceback")
BANNED = re.compile(r"fallback|qwen|small model", re.I)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def load_walk(slug):
    f = os.path.join(ROOT, "projects", slug, "verify-walk.json")
    if not os.path.isfile(f):
        return None, [(k, s) for k, s in WALKS[slug]], 0
    d = json.load(open(f))
    company = d.get("company", "").strip()
    if not company:
        raise SystemExit(f"{f}: missing company")
    steps = [(x["kind"], x.get("selector") or x.get("path")) for x in d["steps"]]
    return company, steps, int(d.get("wait_ms", 1200))

def norm(t):
    return re.sub(r"\s+", " ", t).strip().lower()

def main(slug, base, out):
    os.makedirs(out, exist_ok=True)
    company, steps, wait_ms = load_walk(slug)
    res = {"slug": slug, "steps": [], "errors": [], "changed_actions": 0}
    seen = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1400, "height": 900})
        pg.on("pageerror", lambda e: res["errors"].append("pageerror: " + str(e)))
        pg.on("console", lambda m: m.type == "error" and "status of 409" not in m.text and "status of 403" not in m.text and res["errors"].append("console: " + m.text))
        pg.on("dialog", lambda d: d.accept(d.default_value))
        res["notes"] = []
        def resp(r):
            if r.status == 409: res["notes"].append(f"http 409 {r.url} (designed conflict)")
            elif r.status == 403: res["notes"].append(f"http 403 {r.url} (designed denial)")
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
        def txt():
            t = pg.inner_text("body")
            seen.append(t)
            return t
        res["steps"].append({"step": "load /", "shot": shot("load"), "chars": len(txt())})
        for kind, sel in steps:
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
                pg.wait_for_timeout(wait_ms or (2500 if "workflow" in slug or slug == "onechronos-demo" else 1200))
            after = txt()
            changed = after != before
            ok = len(after) > 200 if kind == "screen" else (changed or kind == "optional")
            if kind == "action" and changed: res["changed_actions"] += 1
            res["steps"].append({"step": f"{kind} {sel}", "ok": ok, "changed": changed, "chars": len(after), "shot": shot(sel)})
        bad = sorted(set(BAD.findall(txt())))
        if bad: res["errors"].append("bad text: " + ",".join(bad))
        if company:
            line = norm(f"Independent portfolio demo built for {company}; not affiliated with {company} and not their product.")
            if not any(line in norm(t) for t in seen):
                res["errors"].append("missing D9 affiliation line for " + company)
            banned = sorted({m.group(0).lower() for t in seen for m in BANNED.finditer(t)})
            if banned: res["errors"].append("banned text: " + ",".join(banned))
        b.close()
    res["pass"] = not res["errors"] and all(s.get("ok", True) for s in res["steps"]) and res["changed_actions"] >= 1
    json.dump(res, open(os.path.join(out, "result.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))
    return 0 if res["pass"] else 1

if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))

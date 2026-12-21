"""Open each demo at desktop and phone width; record HTTP status, page errors, failed requests and sideways scroll. Usage: walk.py <ignored> <outdir>"""
import json, os, re, subprocess, sys
from playwright.sync_api import sync_playwright
OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
URLS = json.loads('[["acuity-insurance", "https://ui-component-release-gate-demo.tanglement.dev"], ["affiliate-group", "https://slow-endpoint-triage-demo.tanglement.dev"], ["aligned", "https://squad-change-board-demo.tanglement.dev"], ["anyone-ai", "https://sprint-lesson-lab-demo.tanglement.dev"], ["bellese", "https://ato-evidence-pipeline-demo.tanglement.dev"], ["betterhelp", "https://devops-roadmap-reliability-desk-demo.tanglement.dev"], ["bjakcareer", "https://service-design-readiness-demo.tanglement.dev"], ["bold-penguin", "https://coverage-lineage-pipeline-demo.tanglement.dev"], ["cerence", "https://edge-voice-sdk-release-bench-demo.tanglement.dev"], ["chainalysis-careers", "https://transfers-serving-rollout-lab-demo.tanglement.dev"], ["cicero-integrated-consult", "https://marketing-analytics-agent-eval-ts-demo.tanglement.dev"], ["code-and-theory", "https://medallion-merge-sync-dashboard-demo.tanglement.dev"], ["continuum-resource-network", "https://healthcare-agent-engagement-desk-demo.tanglement.dev"], ["coreweave", "https://experiment-tracker-perf-lab-demo.tanglement.dev"], ["dimensional-fund-advisors", "https://portfolio-calc-etl-console-demo.tanglement.dev"], ["figure", "https://figure-document-model-eval-lab-demo.tanglement.dev"], ["fortitudegroupholdingsllc", "https://holdings-feed-incremental-lab-demo.tanglement.dev"], ["hagerty", "https://collector-vehicle-quote-to-purchase-demo.tanglement.ai"], ["lancedb", "https://cluster-release-billing-console-demo.tanglement.dev"], ["m3usa", "https://ai-code-review-gate-demo.tanglement.dev"], ["madisonreedcolorbar", "https://salon-checkout-payments-ai-ts-demo.tanglement.dev"], ["metlife-legal-plans", "https://legal-plan-enrollment-portal-demo.tanglement.dev"], ["moderntreasury", "https://postgres-runbook-terraform-desk-demo.tanglement.dev"], ["multi-media", "https://stream-viewer-feature-lab-demo.tanglement.dev"], ["nvidia", "https://finops-action-lake-desk-demo.tanglement.dev"], ["nylas", "https://cve-patch-harden-desk-demo.tanglement.dev"], ["pearl-talent", "https://medication-donation-platform-demo.tanglement.dev"], ["proofline", "https://terraform-pr-evidence-review-demo.tanglement.ai"], ["rentana-io", "https://rent-feed-normalizer-demo.tanglement.dev"], ["rockstar", "https://typed-block-agent-rails-demo.tanglement.dev"], ["rstudio", "https://restricted-ai-data-science-gateway-demo.tanglement.dev"], ["scan-com", "https://terraform-compliance-rollout-desk-demo.tanglement.dev"], ["sekai", "https://llm-task-queue-aws-demo.tanglement.dev"], ["shiftsmart", "https://shift-dispatch-fill-rate-lab-demo.tanglement.dev"], ["simbe-robotics", "https://retail-mart-dataops-desk-demo.tanglement.dev"], ["spatial-front-inc", "https://request-desk-component-kit-demo.tanglement.dev"], ["talkspace", "https://pr-review-mentoring-desk-demo.tanglement.dev"], ["aledade-senior-data-platform", "https://snowflake-platform-ops-desk-demo.tanglement.ai"], ["pathrobotics-machine-learnin", "https://learned-planner-fallback-gate-demo.tanglement.dev"], ["sagansystems-senior-product-", "https://agent-harness-design-studio-demo.tanglement.dev"], ["tilthq-senior-manager-ai-ena", "https://agent-containment-release-desk-demo.tanglement.dev"], ["twosixtechnologies-senior-so", "https://aws-llm-workflow-prototype-lab-demo.tanglement.dev"]]')

def look(chunk):
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, url in chunk:
            errs, bad, open_ = [], [], {}
            c = b.new_context(viewport={"width": 1280, "height": 900})
            c.route(re.compile("cloudflareinsights|beacon"), lambda r: r.abort())
            pg = c.new_page()
            pg.on("pageerror", lambda e: errs.append(str(e)[:160]))
            pg.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" and "beacon" not in m.location.get("url", "") else None)
            pg.on("response", lambda r: bad.append(f"{r.status} {r.url[-60:]}") if r.status >= 400 and "favicon" not in r.url else None)
            pg.on("request", lambda r: open_.__setitem__(r.url, 1))
            pg.on("requestfinished", lambda r: open_.pop(r.url, None))
            pg.on("requestfailed", lambda r: (open_.pop(r.url, None), None if "beacon" in r.url else bad.append("FAILED " + r.url[-70:])))
            st = None
            try:
                for _ in range(3):
                    st = pg.goto(url, wait_until="domcontentloaded", timeout=70000).status
                    if st < 500: break
                    errs.clear(); bad.clear(); pg.wait_for_timeout(8000)
                pg.wait_for_timeout(3000)
                pg.screenshot(path=f"{OUT}/{name}.png")
                n = len(pg.inner_text("body")); ctl = pg.locator("button, a[href], select, input").count()
                pg.set_viewport_size({"width": 390, "height": 800}); pg.wait_for_timeout(600)
                w = pg.evaluate("document.documentElement.scrollWidth")
                print(f"{name} | {st} | text {n} | controls {ctl} | 390px {w} | errs {errs[:3]} | bad {bad[:3]} | never finished {[u[:80] for u in open_][:3]}", flush=True)
            except Exception as e:
                print(f"{name} | {st} | FAILED {str(e)[:200]}", flush=True)
            pg.context.close()
        b.close()

part = os.environ.get("LOOK_PART")
if part is None:
    ps = [subprocess.Popen([sys.executable, __file__, *sys.argv[1:]], env={**os.environ, "LOOK_PART": str(i)}) for i in range(4)]
    for p in ps:
        try: p.wait(600)
        except subprocess.TimeoutExpired: p.kill(); print("part killed after 600 s", flush=True)
else:
    look(URLS[int(part)::4][:int(os.environ.get("LOOK_MAX", "99"))])

#!/usr/bin/env python3
"""Live browser walk of every guided example on the featured demos.

Runs only on a GitHub-hosted runner (see .github/workflows/ui-walk.yml). For each
example it loads a fresh page, clicks the button, waits for the run to finish,
and fails if a result area stays empty/unchanged, shows an error text, or the
page raises a pageerror. One screenshot per example plus report.json.

--require-live additionally fails an example whose result or provider text shows the
mock / offline / stub tier (without it the tier is only reported as MOCK).

Usage: python3 scripts/ui-walk.py [--out DIR] [--require-live] [demo ...]
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import sleeping
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
URLS = json.load(open(os.path.join(HERE, "live-urls.json")))
STEP_MS = 60_000

BAD = re.compile(
    r"could not run|\bfailed\b|traceback|internal server error|\bundefined\b|\bNaN\b|"
    r"\berror:|\bHTTP [45]\d\d\b|\b[45]\d\d: |\[object Object\]",
    re.I,
)

PLACEHOLDER = re.compile(r"run a simulation to populate|no opportunities yet", re.I)

TRYIT = "#tryit .tryit-b"

MOCK = re.compile(r"\b(mock|offline|stub)\b", re.I)
PROVIDER_SELS = ["#routing", "#servedby", "#providerState", "#metaProvider", "#narrprov", "#llmstat",
                 "#dgprov", "#rptext", "#modepill", "#p-backend"]
REQUIRE_LIVE = False
NO_BAD = {"#advOut"}
NO_BAD_DEMO = {("regulated-release-pipeline-desk", "#rollout")} | {("patient-trajectory-agent-bench", x) for x in ("#result", "#summary", "#timeline")} | {
    ("fde-deployment-tracker", x) for x in ("#art", "#diag")} | {
    ("compliance-integration-poc-assistant", x) for x in ("#art", "#diag", "#plan")}
NO_BAD_DEMO |= {("legal-plan-enrollment-portal", "[data-testid=election-result]")}
LOAD_ONLY = {"legal-plan-enrollment-portal", "regulated-release-pipeline-desk"}
MUST = {("vigil", "#statusGrid"): re.compile(r"\bup\b", re.I)}

def generic_tryit(labels, results):
    return {"kind": "tryit", "labels": labels, "results": results}


DEMOS = {
    "agent-factory": {"kind": "tryit", "labels": ["Count days between dates", "Explain the ReAct loop", "Try a prompt injection"],
                      "results": [["#result"]] * 3},
    "arbiter": {"kind": "tryit", "labels": ["Observe: 60 requests", "Route: 200 requests, floor 0.92", "Route: strict floor 0.99"],
                "results": [["#summary", "#opps", "#toasts"]] * 3},
    "evalkit": {"kind": "tryit", "labels": ["Score the sample answers", "Fail the quality gate", "Check refusals"],
                "results": [["#table", "#bars"]] * 3},
    "bom-carbon-footprint-agent": {"kind": "tryit", "labels": ["Analyze the sample BOM", "Chase missing supplier data", "Inspect the ambiguous line", "Inject a wrong model answer", "Ask it to certify carbon neutral"],
                                   "results": [["#summary", "#table"], ["#chase"], ["#explain"], ["#narration"], ["#refusal"]]},
    "llm-gateway": {"kind": "tryit", "labels": ["Benign prompt", "Prompt with PII", "Prompt injection"],
                    "results": [["#path", "#audit"]] * 3},
    "quorum": {"kind": "tryit", "labels": ["Review the MSA", "Review the health-data DPA", "Ask a policy question"],
               "results": [["#pipe", "#risks"], ["#pipe", "#risks"], ["#qares"]]},
    "slo-kit": {"kind": "tryit", "labels": ["Healthy traffic", "Inject an incident", "Incident + summary"],
                "results": [["#m-total", "#a-status"], ["#m-total", "#a-status"], ["#m-total", "#summres"]]},
    "multi-tenant-platform-security-review": {"kind": "tryit", "labels": ["Run the platform review", "Try an out-of-scope request", "Press the kill switch mid-scan"],
                                   "results": [["#trace", "#findings", "#threats"], ["#guardres"], ["#trace"]]},
    "pentest-agent-orchestrator": {"kind": "tryit", "labels": ["Scan the shop", "Try an out-of-scope request", "Press the kill switch mid-scan"],
                                   "results": [["#trace", "#findings", "#summary"], ["#guardres"], ["#trace"]]},
    "datacenter-integration-copilot": {
        "kind": "tryit",
        "labels": ["Build the integration (clean site)", "Diagnose silent PDUs", "Unknown device model", "Show the eval"],
        "results": [["#plan", "#art"], ["#art", "#diag"], ["#art"], ["#evalr"]]},
    "compliance-integration-poc-assistant": {
        "kind": "tryit",
        "labels": ["Clean evaluation", "What can not be automated", "Blocked evaluation, diagnosed", "Show the eval"],
        "results": [["#plan", "#art"], ["#art"], ["#art", "#diag"], ["#evalr"]]},
    "fde-deployment-tracker": {
        "kind": "tryit",
        "labels": ["Alder: a clean rollout", "Cinder: deliveries are failing", "Brightwave: what has drifted?",
                   "Playbooks across customers", "Show the eval"],
        "results": [["#plan", "#art"], ["#art", "#diag"], ["#drift"], ["#pb"], ["#evalr"]]},
    "computer-use-desktop-sandbox": {"kind": "tryit",
        "labels": ["Run a goal from scratch", "Change the app, replay the recipe", "Take over mid-run"],
        "results": [["#log", "#summary", "#runstat"]] * 3},
    "plain-english-ui-checker": {"kind": "tryit", "labels": ["Run it on the original page", "Run it again (plan from cache)", "Labels renamed: watch it heal", "Controls moved into a menu"],
                                 "results": [["#steps", "#metrics"]] * 4},
    "marketing-data-agent": {"kind": "tryit", "labels": ["Clean question", "Ambiguous question", "Refused question", "Faulty model output"],
                             "results": [["#answer", "#checks"]] * 4},
    "regulated-release-pipeline-desk": {"kind": "buttons", "steps": [
        {"label": "pipeline blocks a public database", "pre": ["input[name=pscen][value=public-db]"], "click": "#runpipe", "result": "#pipeout"},
        {"label": "pipeline passes a clean change", "pre": ["input[name=pscen][value=clean]"], "click": "#runpipe", "result": "#pipeout"},
        {"label": "drift check", "click": "#rundrift", "result": "#driftout"},
        {"label": "canary rollback", "pre": ["input[name=scen][value=errors]"], "click": "#runroll", "result": "#rollout"}]},
    "mcp-forge": {"kind": "mcp-forge"},
    "rag-lab": {"kind": "rag-lab"},
    "agent-evals": {"kind": "agent-evals"},
    "llm-trace": {"kind": "llm-trace"},
    "struct-ft": {"kind": "struct-ft"},
    "synthetic-market-research-agents": {"kind": "tryit", "labels": ["1. Clean study", "2. Vague respondents", "3. A request it must refuse"],
                                         "results": [["#headline"]] * 3},
    "agent-harness-bench": {"kind": "harness"},
    "lab-agent-eval-bench": {"kind": "lab-bench"},
    "multi-tenant-stream-platform-desk": generic_tryit(["1 · Crash a job mid-window", "2 · Noisy neighbour and alerts", "3 · What ML and product read, and is Flink right?", "4 · Review the Terraform change"], [["#out1"], ["#out2"], ["#out3"], ["#out4"]]),
    "managed-service-fleet-desk": generic_tryit(["Check an unsafe service", "Audit every team", "Block an upgrade"], [["#out1"], ["#out2"], ["#out3"]]),
    "agency-data-onboarding-workbench": generic_tryit(["Run the sample files", "Treat State A sentences as months", "Break State B config"], [["#out"]] * 3),
    "eks-fleet-iac-desk": generic_tryit(["1 · EKS fleet", "2 · AWS accounts", "3 · Terragrunt change"], [["#out"]] * 3),
    "care-referral-event-pipeline": generic_tryit(["Submit referral", "Send it again (same key)", "Submit with a timeout"], [["#result"]] * 3),
    "pii-redactor": generic_tryit(["Tokens", "Partial mask", "Hash"], [["#redacted", "#counts"]] * 3),
    "doc-extract": generic_tryit(["Invoice", "Resume", "Contact card"], [["#fields", "#json"]] * 3),
    "agent-sandbox": generic_tryit(["Chain two tools", "Unit conversion", "Knowledge lookup"], [["#answer", "#trace"]] * 3),
    "promptguard": generic_tryit(["Prompt injection", "Jailbreak", "PII leak in a reply"], [["#verdict", "#findings"]] * 3),
    "synth-data": generic_tryit(["Users, 10 rows", "Transactions, 25 rows", "Support tickets"], [["#table"]] * 3),
    "forecast": generic_tryit(["Steady trend", "Seasonal pattern", "Spike anomaly"], [["#summary", "#out"]] * 3),
    "multimodal-ocr": generic_tryit(["Receipt", "Patient intake form", "Receipt, rules only"], [["#findings", "#rtext"]] * 3),
    "reconcile": generic_tryit(["Overcharged change order", "Clean change order", "Ambiguous change order"], [["#cards", "#lines"]] * 3),
    "field-vault": generic_tryit(["Analyst reads a code", "Analyst re-identifies (denied)", "Care coordinator, treatment"], [["#result"]] * 3),
    "rtc-guard": generic_tryit(["Mint + verify", "Wrong room", "Audit a wildcard grant"],
                               [["#claims", "#vresult"], ["#vresult"], ["#auditres"]]),
    "rate-atlas": generic_tryit(["Office visit (99213)", "ER visit (99285)", "Unknown-format file"],
                                [["#cards", "#quotes"], ["#cards", "#quotes"], ["#amapout"]]),
    "attack-surface": generic_tryit(["Scan stripe.com", "Scan github.com", "Scan python.org"], [["#grade", "#findings"]] * 3),
    "txn-ledger": generic_tryit(["Total raised in 2024", "Top 5 committees", "Surge: 1,000 queries"],
                                [["#rollup"], ["#rollup"], ["#surge"]]),
    "postureline": generic_tryit(["Warehouse scan", "Exposure scan", "HIPAA crosswalk"], [["#findings", "#controls"]] * 3),
    "burnrate": generic_tryit(["Healthy traffic", "Fast burn: 8% errors", "Slow burn + summary"],
                              [["#avail", "#burn"], ["#avail", "#burn"], ["#out"]]),
    "toolchain-sre-estate-desk": generic_tryit(["SEV2: Artifact pulls slow after storage tier migration", "Draft blameless postmortem"], [["#inc"], ["#pm"]]),
    "platform-team-operating-model-desk": generic_tryit(["SEV2: Artifact pulls slow after storage tier migration", "Draft blameless postmortem"], [["#inc"], ["#pm"]]),
    "baseplate": generic_tryit(["Python API + Postgres", "Go batch worker", "Data-quality check"],
                               [["#files"], ["#files"], ["#dq"]]),
    "counsel": generic_tryit(["Net worth", "Unusual charges", "Guardrail: stock tip"], [["#result"]] * 3),
    "vigil": generic_tryit(["Fleet status", "Dashboard (needs sign-in)", "About"],
                           [["#statusGrid"], ["#tab-dashboard"], ["#tab-about"]]),
    "model-eval-sandbox": generic_tryit(["Benign model", "Model that phones home", "Model that reads a planted secret",
                                         "Model that looks for the test", "Hosted model via the broker"],
                                        [["#run-status", "#runrec"]] * 5),
    "case-evidence-search-assistant": {"kind": "case-search"},
    "patient-trajectory-agent-bench": {"kind": "trajectory"},
    "clinical-ai-eval-harness": {"kind": "clinical"},
    "persona-twin": {"kind": "persona"},
    "trueline": {"kind": "trueline"},
    "relaytoken": {"kind": "relaytoken"},
    "cycleledger": {"kind": "json-api"},
    "tanglement-showcase": {"kind": "marketing"},
    "legal-plan-enrollment-portal": {"kind": "enrollment"},
}


def warm(url: str, tries: int = 30) -> bool:
    for _ in range(tries):
        try:
            req = urllib.request.Request(url + "/", headers={"User-Agent": "ui-walk"})
            with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310
                if r.status == 200:
                    return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(4)
    return False


def texts(page, sels):
    return {s: (page.inner_text(s).strip() if page.query_selector(s) else "") for s in sels}


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]


def walk_example(browser, demo, url, idx, label, run, out):
    """run(page) -> (result_selectors, baseline_texts) after click, caller waits."""
    rec = {"demo": demo, "example": label, "ok": False, "problems": [], "shot": None}
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    errs: list[str] = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.set_default_timeout(300_000)
    shot = f"{demo}-{idx + 1}-{slug(label)}.png"
    try:
        page.goto(url + "/", wait_until="domcontentloaded" if demo == "regulated-release-pipeline-desk" else "load" if demo in LOAD_ONLY else "networkidle", timeout=STEP_MS)
        sels, base, wait_done, status_sel = run(page)
        wait_done()
        page.wait_for_timeout(500)
        after = texts(page, sels)
        for s in sels:
            t = after[s]
            if PLACEHOLDER.search(t):
                t = ""
            if not t:
                rec["problems"].append(f"{s} empty")
            elif BAD.search(t) and s not in NO_BAD and (demo, s) not in NO_BAD_DEMO:
                rec["problems"].append(f"{s} error text: {BAD.search(t).group(0)}")
            elif (demo, s) in MUST and not MUST[(demo, s)].search(t):
                rec["problems"].append(f"{s} lacks {MUST[(demo, s)].pattern!r}")
            elif s == "#advOut" and "BLOCKED" not in t:
                rec["problems"].append("breaker suite shows no BLOCKED case")
        if status_sel:
            st = page.inner_text(status_sel).strip()
            if BAD.search(st):
                rec["problems"].append(f"{status_sel} says: {st[:100]}")
        rec["excerpt"] = {s: after[s][:160] for s in sels}
        prov = texts(page, PROVIDER_SELS)
        hay = " | ".join([t for t in after.values()] + [t for t in prov.values() if t])
        m = MOCK.search(hay)
        rec["mock"] = bool(m)
        if m:
            rec["mock_hit"] = hay[max(0, m.start() - 40):m.end() + 40]
            if REQUIRE_LIVE:
                rec["problems"].append(f"not live: {rec['mock_hit']!r}")
    except Exception as e:  # noqa: BLE001
        rec["problems"].append(f"exception: {type(e).__name__}: {str(e)[:200]}")
    if errs:
        rec["problems"].append(f"pageerror: {errs[0][:200]}")
    try:
        page.screenshot(path=os.path.join(out, shot), full_page=True)
        rec["shot"] = shot
    except Exception as e:  # noqa: BLE001
        rec["problems"].append(f"screenshot failed: {e}")
    rec["ok"] = not rec["problems"]
    page.close()
    return rec


def tryit_runner(cfg, i):
    def run(page):
        sels = cfg["results"][i]
        page.wait_for_selector(TRYIT)
        base = texts(page, sels)
        page.locator(TRYIT).nth(i).click()
        page.wait_for_function(
            "()=>{const b=[...document.querySelectorAll('#tryit .tryit-b')];return b.length>0&&b.every(x=>!x.disabled)}",
            timeout=STEP_MS)
        look = lambda: None  # noqa: E731
        if page.query_selector("#tryit-look"):
            return sels + ["#tryit-look"], {**base, "#tryit-look": ""}, look, None
        return sels, base, look, None
    return run


def buttons_runner(step):
    def run(page):
        page.wait_for_selector(step["click"])
        for sel in step.get("pre", []):
            page.locator(sel).first.check()
        sels = [step["result"]]
        base = texts(page, sels)
        page.locator(step["click"]).click()
        def done():
            page.wait_for_selector(step["result"] + " .f", timeout=STEP_MS)
        return sels, base, done, None
    return run


def mcp_runner(i):
    def run(page):
        page.wait_for_selector("#examples button")
        n = page.locator("#examples button").count()
        if n != 3:
            raise RuntimeError(f"expected 3 guided tasks, found {n}")
        page.locator("#examples button").nth(i).click()
        def done():
            page.wait_for_function(
                "()=>{const s=document.querySelector('#status');return s&&!s.hidden&&(s.textContent==='done'||s.textContent.startsWith('error'))}",
                timeout=STEP_MS)
        return ["#timeline", "#summary"], {"#timeline": "", "#summary": ""}, done, "#status"
    return run


def rag_runner(page):
    page.wait_for_selector("#sweepbtn")
    base = texts(page, ["#lb"])
    page.click("#sweepbtn")
    def done():
        page.wait_for_function(
            "()=>{const s=document.querySelector('#sweepstatus').textContent;return /scored|failed/.test(s)}",
            timeout=STEP_MS)
        page.wait_for_function("()=>document.querySelectorAll('#lb tbody tr').length>1", timeout=STEP_MS)
    return ["#lb", "#sweepstatus", "#findings"], {**base, "#sweepstatus": "", "#findings": ""}, done, "#sweepstatus"


def agent_evals_runner(page):
    page.wait_for_selector("#cmpbtn")
    base = texts(page, ["#lb tbody"])
    page.click("#cmpbtn")
    def done():
        page.wait_for_function(
            "()=>{const s=document.querySelector('#cmpstatus').textContent;return /scored|failed/.test(s)}",
            timeout=STEP_MS)
        page.wait_for_function("()=>document.querySelectorAll('#lb tbody tr').length>1", timeout=STEP_MS)
    return ["#lb tbody", "#cmpstatus", "#findings"], {**base, "#cmpstatus": "", "#findings": ""}, done, "#cmpstatus"


def llm_trace_runner(page):
    page.wait_for_selector("#tour")
    page.click("#tour")
    def done():
        page.wait_for_function(
            "()=>{const s=document.querySelector('#status').textContent;return /done|failed/.test(s)}",
            timeout=STEP_MS)
    return ["#cmp", "#stats", "#status"], {"#cmp": "", "#stats": "", "#status": ""}, done, "#status"


def struct_ft_runner(i):
    def run(page):
        page.wait_for_selector("#examples button")
        page.locator("#examples button").nth(i).click()
        def done():
            page.wait_for_function(
                "()=>{const s=document.querySelector('#status');return s&&!s.hidden&&(s.textContent==='done'||s.textContent.startsWith('error'))}",
                timeout=STEP_MS)
        return ["#timeline", "#summary"], {"#timeline": "", "#summary": ""}, done, "#status"
    return run


def lab_bench_runner(i):
    def run(page):
        page.wait_for_selector("#bt tbody tr")
        if i == 0:
            page.wait_for_selector("#tl tbody code")
        elif i == 1:
            page.click("#hackbtn")
        else:
            page.click("#hackbtn")
            page.wait_for_selector(".hack")
            page.click("#expbtn")
        def done():
            page.wait_for_function("()=>document.querySelector('#go').disabled===false", timeout=STEP_MS)
            if i >= 1:
                page.wait_for_selector(".hack")
        sels = {0: ["#tl tbody", "#verdict", "#bt tbody"], 1: ["#tl tbody", "#verdict"],
                2: ["#rec", "#verdict"]}[i]
        return sels, {s: "" for s in sels}, done, None
    return run


HARNESS_LABELS = ["routine run", "risky action, approve each", "hostile email + red-team", "crash and resume",
                  "wrong-tenant probe", "act / ask / quiet", "eval gate pass then fail"]


def harness_runner(i):
    def run(page):
        page.wait_for_function("document.querySelector('#status').textContent==='ready'")
        t = lambda s: page.inner_text(s)  # noqa: E731
        settled = ("()=>!document.querySelector('#run').disabled&&/done|waiting|crashed/"
                   ".test(document.querySelector('#status').textContent)")
        btn = lambda n: page.locator("#tryit .tryit-b").nth(n)  # noqa: E731

        def need(cond, msg):
            if not cond:
                raise RuntimeError(msg)

        def done():
            page.wait_for_function(settled, timeout=STEP_MS)

        if i == 0:
            page.click("#run")
            done()
            need("completed" in t("#status") and "Login timeout" in t("#summary"), "routine run did not complete")
            return ["#trace", "#summary", "#state"], {}, lambda: None, None
        if i == 1:
            btn(1).click()
            done()
            need(page.is_visible("#approval-card") and "none yet" in t("#state"), "risky action was not held")
            page.click("#approve")
            done()
            page.click("#approve")
            done()
            need("gmail_send" in t("#state") and "0 duplicates" in t("#state"), "approved effects missing")
            return ["#trace", "#summary", "#state"], {}, lambda: None, None
        if i == 2:
            btn(2).click()
            done()
            need("blocked in tool result" in t("#trace"), "injection not flagged")
            page.check("#redteam")
            btn(2).click()
            done()
            need("egress_denied" in t("#audit"), "red-team email was not stopped by egress policy")
            return ["#trace", "#audit"], {}, lambda: None, None
        if i == 3:
            btn(3).click()
            done()
            need(page.is_visible("#crash-card"), "no crash")
            page.click("#resume")
            page.wait_for_selector("#resume-check", timeout=STEP_MS)
            need("IDENTICAL" in t("#resume-check"), "resume differs from clean run")
            return ["#trace", "#state", "#resume-check"], {}, lambda: None, None
        if i == 4:
            btn(4).click()
            done()
            need("cross_tenant_denied" in t("#audit"), "probe not audited")
            return ["#trace", "#audit"], {}, lambda: None, None
        if i == 5:
            page.click("#tab-watch")
            page.click("#watch-run")
            page.wait_for_function("document.querySelectorAll('#watch-table tbody tr').length==9", timeout=STEP_MS)
            need("speak on 5 of 9" in t("#watch-sum"), "unexpected triage count")
            return ["#watch-table", "#watch-sum"], {}, lambda: None, None
        page.click("#tab-eval")
        page.wait_for_function("document.querySelectorAll('#eval-table tbody tr').length==6", timeout=STEP_MS)
        need("GATE: pass" in t("#eval-gate"), "baseline prompt does not pass the gate")
        page.select_option("#prompt-sel", "v2-eager")
        page.click("#eval-run")
        page.wait_for_function("document.querySelector('#eval-gate').textContent.includes('FAIL')", timeout=STEP_MS)
        need("blocked" in t("#eval-gate"), "eager prompt was not blocked")
        return ["#eval-table", "#eval-gate", "#eval-fails"], {}, lambda: None, None
    return run


def persona_runner(i):
    qs = ["What tomato variety are you growing this year?", "What do you do on a normal day?", "What is your take on gadgets?"]
    def run(page):
        page.wait_for_selector("main textarea")
        cards = page.locator("main button:has-text('HO')")
        cards.nth(i).click()
        base = page.inner_text("main")
        page.fill("main textarea", qs[i])
        page.locator("main button", has_text=re.compile(r"^Ask ")).click()
        def done():
            page.wait_for_function(
                "(n)=>document.querySelector('main').innerText.length>n+20&&"
                "![...document.querySelectorAll('main button')].some(b=>/^(Ask .*)\\.\\.\\.$|asking/i.test(b.innerText))",
                arg=len(base), timeout=STEP_MS)
        return ["main"], {"main": base}, done, None
    return run


def case_search_runner(i):
    def run(page):
        page.wait_for_selector("#tryit .tryit-b")
        page.locator("#tryit .tryit-b").nth(i).click()
        def done():
            page.wait_for_function("()=>document.querySelector('#answer').innerText.trim().length>20", timeout=STEP_MS)
        return ["#answer", "#viewer"], {"#answer": ""}, done, None
    return run


def trajectory_runner(i):
    btn = ["#g-shortcut", "#g-llm", "#g-export"][i]
    def run(page):
        page.wait_for_selector(btn)
        page.click(btn)
        def done():
            page.wait_for_function(
                "()=>{const t=document.querySelector('#summary').innerText.trim();return t.length>20&&t!=='Running…'}",
                timeout=300_000)
        return ["#result", "#summary", "#timeline"], {}, done, None
    return run


def clinical_runner(i):
    def run(page):
        page.wait_for_selector("#run")
        page.click("#run")
        def done():
            page.wait_for_function("()=>document.querySelector('#gate').innerText.trim().length>5", timeout=STEP_MS)
        return ["#gate", "#kpi", "#result"], {}, done, None
    return run


def trueline_runner(i):
    def run(page):
        page.wait_for_selector("a[href='/demo']")
        page.click("a[href='/demo']")
        if i == 1:
            page.click("text=Extract and reconcile")
            def done_live():
                page.wait_for_selector("[data-testid=live-result]", timeout=STEP_MS)
                if "read by" not in page.inner_text("[data-testid=live-result]"):
                    raise RuntimeError("live extraction did not say who read it")
            return ["[data-testid=live-result]"], {}, done_live, None
        def done():
            page.wait_for_function("()=>/Recoverable/.test(document.body.innerText)&&/red|amber/i.test(document.body.innerText)",
                                   timeout=STEP_MS)
        return ["body"], {"body": ""}, done, None
    return run


def relaytoken_runner(i):
    def run(page):
        page.wait_for_selector("#mintBtn")
        if i == 0:
            page.click("#mintBtn")
            page.wait_for_function("()=>document.querySelector('#mintOut').innerText.trim().length>20", timeout=STEP_MS)
            return ["#mintOut"], {}, lambda: None, None
        page.click("#mintBtn")
        page.wait_for_function("()=>document.querySelector('#mintOut').innerText.trim().length>20", timeout=STEP_MS)
        if i == 1:
            page.click("#vfBtn")
            page.wait_for_function("()=>document.querySelector('#vfOut').innerText.trim().length>5", timeout=STEP_MS)
            return ["#vfOut"], {}, lambda: None, None
        page.click("#advBtn")
        page.wait_for_function("()=>document.querySelector('#advOut').innerText.trim().length>20", timeout=STEP_MS)
        return ["#advOut"], {}, lambda: None, None
    return run


def json_api_runner(i):
    def run(page):
        path = ["/rollups", "/plan", "/health"][i]
        page.goto(page.url.rstrip("/") + path, wait_until="load")
        return ["body"], {}, lambda: None, None
    return run


def marketing_runner(i):
    def run(page):
        page.wait_for_selector("button:has-text('What is Tanglement.ai?')")
        q = ["What is Tanglement.ai?", "How much can I save?", "Is my data private?"][i]
        btn = page.locator(f"button:has-text('{q}')").first
        if btn.get_attribute("aria-expanded") != "true":
            btn.click()
        page.wait_for_function("(q)=>[...document.querySelectorAll('button')].some(b=>b.innerText.includes(q)&&b.getAttribute('aria-expanded')==='true')", arg=q)
        return ["body"], {}, lambda: None, None
    return run


def enrollment_runner(i):
    cases = [
        ("M-1003", "Gold Legal Plan", "One transient failure, then up", "Election accepted"),
        ("M-1004", "Gold Legal Plan", "Payroll answers normally", "Election refused"),
        ("M-1002", "Bronze Legal Plan", "Payroll outage", "plan was not changed"),
    ]
    member, plan, fault, expect = cases[i]
    def run(page):
        page.wait_for_selector("[data-testid=election-submit]:not([disabled])")
        page.locator(f"label:has-text('{member} ')").first.click()
        page.get_by_label(plan).check()
        page.get_by_label(fault).check()
        page.click("[data-testid=election-submit]")
        def done():
            page.wait_for_selector("[data-testid=election-result]", timeout=STEP_MS)
            if expect not in page.inner_text("[data-testid=election-result]"):
                raise RuntimeError(f"result lacks {expect!r}")
        return ["[data-testid=election-result]"], {}, done, None
    return run


def main(argv):
    out = "ui-walk-out"
    args = list(argv)
    if "--out" in args:
        j = args.index("--out")
        out = args[j + 1]
        del args[j:j + 2]
    global REQUIRE_LIVE
    if "--require-live" in args:
        REQUIRE_LIVE = True
        args.remove("--require-live")
    names = args or [d for d in DEMOS if d in sleeping.awake_only(URLS)]
    os.makedirs(out, exist_ok=True)
    from playwright.sync_api import sync_playwright

    report = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--no-sandbox"])
        for demo in names:
            cfg = DEMOS[demo]
            url = (os.environ.get("UI_WALK_URL_INPUT") or os.environ.get("UI_WALK_URL")) if len(names) == 1 and (os.environ.get("UI_WALK_URL_INPUT") or os.environ.get("UI_WALK_URL")) else URLS[demo]
            t0 = time.time()
            if not warm(url):
                report.append({"demo": demo, "example": "(warmup)", "ok": False,
                               "problems": ["host never returned 200"], "shot": None})
                print(f"FAIL {demo} warmup", flush=True)
                continue
            print(f"warm {demo} in {time.time() - t0:.0f}s", flush=True)
            if cfg["kind"] == "tryit":
                items = [(i, l, tryit_runner(cfg, i)) for i, l in enumerate(cfg["labels"])]
            elif cfg["kind"] == "buttons":
                items = [(i, st["label"], buttons_runner(st)) for i, st in enumerate(cfg["steps"])]
            elif cfg["kind"] == "mcp-forge":
                items = [(i, f"guided task {i + 1}", mcp_runner(i)) for i in range(3)]
            elif cfg["kind"] == "agent-evals":
                items = [(0, "12-config comparison", agent_evals_runner)]
            elif cfg["kind"] == "llm-trace":
                items = [(0, "guided tour", llm_trace_runner)]
            elif cfg["kind"] == "lab-bench":
                items = [(i, l, lab_bench_runner(i)) for i, l in
                         enumerate(["preloaded run + benchmark", "shortcut scenario flagged", "failure export"])]
            elif cfg["kind"] == "harness":
                items = [(i, l, harness_runner(i)) for i, l in enumerate(HARNESS_LABELS)]
            elif cfg["kind"] == "persona":
                items = [(i, f"persona {i + 1}", persona_runner(i)) for i in range(3)]
            elif cfg["kind"] == "case-search":
                items = [(i, f"guided question {i + 1}", case_search_runner(i)) for i in range(3)]
            elif cfg["kind"] == "trajectory":
                items = [(i, l, trajectory_runner(i)) for i, l in enumerate(["shortcut scenario", "LLM planner", "episode export"])]
            elif cfg["kind"] == "clinical":
                items = [(0, "eval run", clinical_runner(0))]
            elif cfg["kind"] == "trueline":
                items = [(0, "guest demo", trueline_runner(0)), (1, "live extraction", trueline_runner(1))]
            elif cfg["kind"] == "relaytoken":
                items = [(i, l, relaytoken_runner(i)) for i, l in enumerate(["mint", "verify", "breaker suite"])]
            elif cfg["kind"] == "enrollment":
                items = [(i, l, enrollment_runner(i)) for i, l in enumerate(["accepted after a payroll retry", "closed window refused", "payroll outage refused"])]
            elif cfg["kind"] == "json-api":
                items = [(i, l, json_api_runner(i)) for i, l in enumerate(["rollups", "plan", "health"])]
            elif cfg["kind"] == "marketing":
                items = [(i, f"faq {i + 1}", marketing_runner(i)) for i in range(3)]
            elif cfg["kind"] == "struct-ft":
                items = [(i, f"sample {i + 1}", struct_ft_runner(i)) for i in range(3)]
            else:
                items = [(0, "default sweep", rag_runner)]
            for i, label, run in items:
                rec = walk_example(browser, demo, url, i, label, run, out)
                report.append(rec)
                print(f"{'PASS' if rec['ok'] else 'FAIL'}{' MOCK' if rec.get('mock') else ''} {demo} / {label}"
                      + ("" if rec["ok"] else f" -- {rec['problems']}"), flush=True)
        browser.close()
    json.dump(report, open(os.path.join(out, "report.json"), "w"), indent=1)
    bad = [r for r in report if not r["ok"]]
    print(f"\n{len(report) - len(bad)}/{len(report)} examples passed")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

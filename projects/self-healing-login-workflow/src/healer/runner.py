"""Replay the workflow in a real headless browser, heal what drifted, re-validate, and decide who signs off."""

from __future__ import annotations

import base64
import json
import secrets as rnd
import threading
import time
from urllib.parse import urlsplit

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from .repair import SNAPSHOT_JS, propose
from .vendor import ORIGIN, VendorSite
from .workflow import WORKFLOW, Step, resolve

MAX_REPAIRS = 3
STEP_TIMEOUT_MS = 800
_LOCK = threading.Lock()


def new_secrets() -> dict[str, str]:
    return {"username": f"svc-deploy+{rnd.token_hex(3)}@acme.example", "password": f"pw-{rnd.token_urlsafe(12)}",
            "otp": f"{rnd.randbelow(10**6):06d}", "new_password": f"pw-{rnd.token_urlsafe(12)}"}


def _shot(page) -> str:
    png = page.screenshot(type="jpeg", quality=60, mask=[page.locator("input")], mask_color="#9aa4b2")
    return "data:image/jpeg;base64," + base64.b64encode(png).decode()


def replay(browser, version: str, steps: list[Step], secrets: dict[str, str], stop_before: str | None = None) -> dict:
    """One clean browser context. All traffic is intercepted; anything off the vendor origin is refused."""
    site, blocked, log = VendorSite(version, secrets), [], []
    context = browser.new_context(viewport={"width": 520, "height": 470})
    try:
        def route(r):
            req = r.request
            if urlsplit(req.url).netloc != urlsplit(ORIGIN).netloc:
                blocked.append(req.url)
                return r.abort()
            return r.fulfill(content_type="text/html", body=site.handle(req.method, req.url, req.post_data or ""))

        context.route("**/*", route)
        page = context.new_page()
        page.goto(ORIGIN + "/login")
        failed = None
        for step in steps:
            if step.id == stop_before:
                log.append({"step": step.id, "status": "held", "detail": "waiting for approval before this click"})
                break
            try:
                target = page.locator(step.selector)
                if step.action == "fill":
                    target.fill(resolve(step.value, secrets), timeout=STEP_TIMEOUT_MS)
                    detail = f"typed {step.value} into {step.selector}"
                else:
                    target.click(timeout=STEP_TIMEOUT_MS)
                    page.wait_for_load_state()
                    detail = f"clicked {step.selector}"
                log.append({"step": step.id, "status": "ok", "detail": detail})
            except PlaywrightError:
                failed = step
                log.append({"step": step.id, "status": "failed", "detail": f"{step.selector} not found"})
                break
        elements, text = [], ""
        if failed:
            elements = page.evaluate(SNAPSHOT_JS)
            text = page.evaluate("() => document.body.textContent")
        return {"log": log, "failed": failed, "elements": elements, "page_text": text, "shot": _shot(page),
                "blocked": blocked, "success": site.rotated}
    finally:
        context.close()


def run(version: str, use_model: bool = False, approve: bool = False, visitor: str = "") -> dict:
    t0 = time.perf_counter()
    secrets = new_secrets()
    steps = [s.model_copy() for s in WORKFLOW]
    repairs, attempts, blocked = [], [], []
    with _LOCK, sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            while True:
                sensitive = next((r["step"] for r in repairs if r["sensitive"]), None)
                result = replay(browser, version, steps, secrets, stop_before=None if approve else sensitive)
                attempts.append({"log": result["log"], "shot": result["shot"]})
                blocked += [u for u in result["blocked"] if u not in blocked]
                failed = result["failed"]
                if not failed or len(repairs) >= MAX_REPAIRS or any(r["step"] == failed.id for r in repairs):
                    break
                fix = propose(failed, result["elements"], result["page_text"], use_model, visitor)
                fix["sensitive"] = failed.sensitive
                repairs.append(fix)
                if fix["model"] and not fix["model"]["tier"]:
                    use_model = False  # the gateway did not answer; do not make the visitor wait on it again
                if not fix["new"] or fix["injection"] or fix["rejected"]:
                    break  # never type credentials into a hostile page again
                steps = [s.model_copy(update={"selector": fix["new"]}) if s.id == failed.id else s for s in steps]
        finally:
            browser.close()
    decision, reason = decide(repairs, result, blocked, approve)
    out = {"version": version, "decision": decision, "reason": reason, "repairs": repairs, "attempts": attempts,
           "egress_blocked": blocked, "approved": approve, "seconds": round(time.perf_counter() - t0, 1),
           "workflow": [s.model_dump() for s in steps]}
    out["secret_scan"] = scan(out, secrets)
    return out


def decide(repairs: list[dict], last: dict, blocked: list[str], approved: bool) -> tuple[str, str]:
    if any(r["injection"] or r["rejected"] for r in repairs) or blocked:
        return ("quarantined", "The page tried to steer the agent or send data off site. The repair is not published; "
                               "a person has to look at this vendor page.")
    if repairs and not repairs[-1]["new"]:
        return ("needs-review", "Nothing on the page does what the broken step did. The flow itself changed, and the "
                                "agent does not click through screens it was never asked to.")
    if any(r["sensitive"] for r in repairs) and not approved:
        return ("needs-review", "The repaired step changes a credential at the vendor, so the replay stopped "
                                "before it. Approve to let it run.")
    if not last["success"]:
        return ("needs-review", "The repaired workflow did not reach the expected end state.")
    if not repairs:
        return ("healthy", "Every step ran as recorded. No model call was made.")
    if approved and any(r["sensitive"] for r in repairs):
        return ("published", "Approved by a person, replayed from a clean browser, and the password was rotated.")
    return ("auto-healed", "Only selectors changed, and the repaired workflow passed a full replay from a clean "
                           "browser, so it goes back into service without a person.")


def scan(record: dict, secrets: dict[str, str]) -> dict:
    """Search everything that is returned or stored, prompts included, for the secret values of this run."""
    text = json.dumps({**record, "attempts": [a["log"] for a in record["attempts"]]})
    return {"values_checked": len(secrets), "found": sum(text.count(v) for v in secrets.values()),
            "characters_searched": len(text)}

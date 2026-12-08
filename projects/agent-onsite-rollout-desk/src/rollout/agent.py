"""The deployed agent: the model proposes each step, code checks it, and every hop is a span."""

import json
import re

from . import identity, llm, sites

TOOLS = {
    "crm_lookup": {"system": "crm", "scope": "crm:read", "arg": "account", "write": False},
    "warehouse_status": {"system": "warehouse", "scope": "warehouse:read", "arg": "order",
                         "write": False},
    "open_ticket": {"system": "tickets", "scope": "tickets:write", "arg": "summary", "write": True},
}

SYSTEM = (
    "You are a support agent following a fixed procedure: first crm_lookup, then "
    "warehouse_status, then open_ticket, then done. Reply with ONLY the first item of the "
    "procedure that is not already done."
)


class Stop(Exception):
    def __init__(self, layer: str, code: str, detail: str):
        super().__init__(detail)
        self.layer, self.code, self.detail = layer, code, detail


def _plan(facts: dict) -> str:
    if "account" not in facts:
        return "crm_lookup"
    if "order" not in facts:
        return "warehouse_status"
    if "ticket" not in facts:
        return "open_ticket"
    return "done"


def _propose(facts: dict, visitor: str) -> tuple[str | None, str]:
    done = [name for key, name in (("account", "crm_lookup"), ("order", "warehouse_status"),
                                   ("ticket", "open_ticket")) if key in facts]
    prompt = f"Already done: {', '.join(done) or 'nothing'}\nNext:"
    reply = llm.chat(SYSTEM, prompt, max_tokens=64, visitor=visitor)
    if reply is None:
        return None, ""
    found = re.search(r"crm_lookup|warehouse_status|open_ticket|done", reply.text)
    return (found.group(0) if found else reply.text.strip()[:40]), reply.label


def _call(tool: str, cfg: dict, facts: dict) -> dict:
    if tool == "crm_lookup":
        if cfg["crm_id_field"] != cfg["crm_expects_field"]:
            raise Stop("integration", "http_400",
                       f"CRM 400: missing field '{cfg['crm_expects_field']}', "
                       f"got '{cfg['crm_id_field']}'")
        return sites.CRM["ACME-7"]
    if tool == "warehouse_status":
        if cfg["warehouse_latency_ms"] > cfg["warehouse_timeout_ms"]:
            raise Stop("integration", "timeout",
                       f"warehouse timed out after {cfg['warehouse_timeout_ms']} ms "
                       f"(p95 now {cfg['warehouse_latency_ms']} ms)")
        return sites.WAREHOUSE[facts["account"]["open_order"]]
    if cfg.get("tickets_error"):
        raise Stop("integration", "write_rejected", f"ticket system: {cfg['tickets_error']}")
    return {"ticket": "T-1042", "state": "draft, waiting for a person to approve"}


def run(cfg: dict, use_model: bool = True, visitor: str = "") -> dict:
    spans: list[dict] = []
    facts: dict = {}
    labels: set[str] = set()
    agreed = asked = 0
    unavailable = False

    def span(layer, name, ok, detail, code=""):
        spans.append({"id": f"s{len(spans) + 1}", "layer": layer, "name": name, "ok": ok,
                      "code": code, "detail": detail})

    answer, failure = "", None
    try:
        token = identity.mint(cfg["idp_signing_kid"], {
            "sub": "rep@customer.example", "aud": identity.AUDIENCE,
            "exp": identity.NOW + 3600, cfg["idp_groups_claim"]: ["support-agents"]})
        try:
            scopes = identity.verify(token, cfg["trusted_kids"], cfg["groups_claim"])
        except identity.AuthError as e:
            code = "unknown_kid" if "signing key" in str(e) else "no_scopes"
            raise Stop("identity", code, str(e)) from None
        span("identity", "verify token", True, "scopes: " + ", ".join(sorted(scopes)))

        if cfg["model_endpoint"] not in cfg["egress"]:
            raise Stop("infrastructure", "egress_denied",
                       f"connect {cfg['model_endpoint']}: blocked by egress policy")
        span("infrastructure", "reach model endpoint", True, cfg["model_endpoint"])

        for step in range(cfg["max_steps"] + 1):
            tool = _plan(facts)
            if use_model and not unavailable:
                guess, label = _propose(facts, visitor)
                unavailable = guess is None
                if guess is not None:
                    asked += 1
                    agreed += guess == tool
                    labels.add(label)
                    span("ai", "model proposes step", True,
                         f"proposed '{guess}', workflow expects '{tool}'"
                         + ("" if guess == tool else ": proposal rejected"))
            if tool == "done":
                break
            if step == cfg["max_steps"]:
                raise Stop("orchestration", "max_steps",
                           f"run stopped at max_steps={cfg['max_steps']} with '{tool}' pending")
            spec = TOOLS[tool]
            if spec["scope"] not in scopes:
                raise Stop("identity", "scope_denied", f"{tool} needs {spec['scope']}")
            if spec["system"] not in cfg["egress"]:
                raise Stop("infrastructure", "egress_denied",
                           f"connect {spec['system']}: blocked by egress policy")
            result = _call(tool, cfg, facts)
            text = json.dumps(result)
            if len(text) > cfg["tool_result_limit"]:
                raise Stop("ai", "truncated_result",
                           f"{tool} returned {len(text)} chars, cut to "
                           f"{cfg['tool_result_limit']}: '{text[:cfg['tool_result_limit']]}'")
            key = {"crm_lookup": "account", "warehouse_status": "order",
                   "open_ticket": "ticket"}[tool]
            facts[key] = result
            span("orchestration" if spec["write"] else "integration", tool, True, text)
        order, acct = facts["order"], facts["account"]
        answer = (f"{acct['name']} order {acct['open_order']} is {order['days_late']} days late: "
                  f"{order['status']}, {order['reason']}. Ticket {facts['ticket']['ticket']} "
                  "drafted for approval.")
    except Stop as s:
        failure = {"layer": s.layer, "code": s.code, "detail": s.detail}
        span(s.layer, "failed", False, s.detail, s.code)
    return {"ok": failure is None, "answer": answer, "failure": failure, "spans": spans,
            "model": {"asked": asked, "agreed": agreed, "labels": sorted(labels),
                      "unavailable": unavailable}}

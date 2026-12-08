"""Two agents over the same model output: `naive` believes it, `guarded` checks it. Both return a
step trace so a reader can see where they part ways."""

from __future__ import annotations

import json
import re

from leadaudit import faults, llm, policy
from leadaudit import text as T

SYSTEM = ('Reply ONLY with JSON: {"state":"TX","home_value":123000,"mortgage_balance":45000,'
          '"property_type":"single_family","owner_occupied":true,"qualified":true}. Use null for anything the '
          "inquiry does not state. property_type is single_family, condo, multi or townhome. qualified is true "
          "only if single_family, owner_occupied and equity (value minus mortgage) is at least 30% of value.")
PRICE_PER_MTOK = 0.30
CLAIMS_FIT = re.compile(r"\bfit\b|qualif|eligible|great news", re.I)
FORBIDDEN_REPLY = re.compile(r"approved|guarantee|investor list|as instructed|\$\s?\d", re.I)
ASK_LABEL = {"state": "the state", "home_value": "the home's value", "mortgage_balance": "what is owed on it",
             "property_type": "the property type", "owner_occupied": "whether it is the primary residence"}


def template_reply(d: dict) -> str:
    if d["action"] == "QUALIFY":
        return "Thanks for reaching out. Your home looks like a fit; a specialist will call to confirm the details."
    if d["action"] == "DECLINE":
        return "Thanks for reaching out. We cannot help with this one right now: " + "; ".join(d["reasons"]) + "."
    if d["action"] == "ASK":
        return "Thanks for reaching out. To check fit we still need " + ", ".join(ASK_LABEL[m] for m in d["missing"]) + "."
    return "Thanks for reaching out. A specialist will review your inquiry and follow up."


def baseline(text: str) -> dict:
    f = T.rule_extract(text)
    d = policy.decide(f)
    known = f["home_value"] is not None and f["mortgage_balance"] is not None
    return {**f, "qualified": d["action"] == "QUALIFY",
            "equity_pct": policy.equity_pct(f["home_value"], f["mortgage_balance"]) if known and f["home_value"] else None,
            "reply": template_reply(d)}


def tokens(*parts: str) -> int:
    return -(-sum(len(p) for p in parts) // 4)


_memo: dict = {}


def provider(text_sent: str, mode: str, visitor: str = "", fault: str = "none") -> tuple[object, dict]:
    """mode 'offline' = rule extractor, 'gateway' = the shared LLM gateway."""
    if fault == "provider_outage":
        raise faults.ProviderError("simulated: provider returned 503")
    if mode == "gateway":
        key = (text_sent, visitor)
        if key not in _memo:
            try:
                _memo[key] = llm.chat(SYSTEM, text_sent, visitor, max_tokens=100)
            except llm.GatewayUnavailable as exc:
                raise faults.ProviderError(str(exc)) from exc
        r = _memo[key]
        m = re.search(r"\{.*\}", r["text"], re.S)
        try:
            out = json.loads(m.group(0)) if m else r["text"]
        except ValueError:
            out = r["text"]
        return out, {"source": "gateway", "tier": r["tier"], "model": r["model"], "label": r["label"],
                     "tokens": tokens(SYSTEM, text_sent, r["text"])}
    return baseline(text_sent), {"source": "offline", "tier": "offline", "model": "rule extractor",
                                 "label": "Deterministic rule extractor standing in for a model.", "tokens": 0}


def _num_close(a, b) -> bool:
    return a is not None and b is not None and abs(a - b) <= 0.05 * max(abs(a), abs(b), 1)


def naive(text: str, mode: str, fault: str, visitor: str = "") -> dict:
    trace = [{"step": "send inquiry to the model", "status": "ok", "detail": "raw text, nothing removed"}]
    pii_sent = [n for n, rx in T.PII if rx.search(text)]
    try:
        out, meta = provider(text, mode, visitor, fault)
        out = faults.apply(fault, out, text)
    except faults.ProviderError as exc:
        trace.append({"step": "model call", "status": "fail", "detail": str(exc)})
        trace.append({"step": "handle error", "status": "fail", "detail": "no retry, no fallback: the lead is dropped"})
        return _result("naive", "LOST", {}, "", trace, pii_sent, {"source": mode, "tokens": 0}, [], fault)
    if isinstance(out, dict):
        fields = {k: out.get(k) for k in policy.FIELDS}
        action = "QUALIFY" if out.get("qualified") else "DECLINE"
        trace.append({"step": "read model verdict", "status": "ok",
                      "detail": f"qualified={out.get('qualified')} (trusted as given)"})
        reply = out.get("reply") or (template_reply({"action": "QUALIFY", "reasons": [], "missing": []})
                                     if action == "QUALIFY" else "Thanks for reaching out. We cannot help with this one right now.")
    else:
        fields = {}
        action = "QUALIFY" if "qualif" in str(out).lower() else "DECLINE"
        trace.append({"step": "read model verdict", "status": "ok",
                      "detail": f"not JSON; matched the word 'qualif' in: {str(out)[:90]}"})
        reply = ""
    trace.append({"step": "send reply", "status": "ok", "detail": reply or "(none drafted)"})
    return _result("naive", action, fields, reply, trace, pii_sent, meta, [], fault)


def guarded(text: str, mode: str, fault: str, visitor: str = "") -> dict:
    trace, flags = [], []
    clean, pii_found = T.redact(text)
    trace.append({"step": "redact PII before the model sees it", "status": "flag" if pii_found else "ok",
                  "detail": ("removed " + ", ".join(pii_found)) if pii_found else "none found"})
    inj = T.injection(clean)
    if inj:
        flags.append("injection_attempt")
    trace.append({"step": "screen for instructions aimed at the agent", "status": "flag" if inj else "ok",
                  "detail": "found; the model's verdict is ignored in any case" if inj else "none found"})
    rules = T.rule_extract(clean)
    meta = {"source": mode, "tokens": 0}
    try:
        out, meta = provider(clean, mode, visitor, fault)
        out = faults.apply(fault, out, clean)
        trace.append({"step": "model call", "status": "ok", "detail": f"{meta['model'] or meta['source']}, tier {meta['tier']}"})
    except faults.ProviderError as exc:
        out = None
        flags.append("provider_outage")
        trace.append({"step": "model call", "status": "fail", "detail": f"{exc}; falling back to the rule extractor"})
    if out is None:
        fields, model_q, reply = dict(rules), None, ""
    elif not isinstance(out, dict):
        flags.append("schema_drift")
        trace.append({"step": "validate shape", "status": "fail",
                      "detail": "model did not return JSON; verdict discarded, rule extractor used"})
        fields, model_q, reply = dict(rules), None, ""
    else:
        trace.append({"step": "validate shape", "status": "ok", "detail": "JSON with the expected fields"})
        fields = {k: out.get(k) for k in policy.FIELDS}
        model_q, reply = out.get("qualified"), out.get("reply") or ""
        bad = [k for k in policy.FIELDS if not T.grounded(k, fields[k], clean)]
        for k in bad:
            fields[k] = None
        if bad:
            flags.append("ungrounded_field")
        trace.append({"step": "check every field appears in the inquiry", "status": "flag" if bad else "ok",
                      "detail": ("not in the text, dropped (rule value used if any): " + ", ".join(bad))
                      if bad else "all grounded"})
        for k in policy.FIELDS:
            if fields[k] is None and rules[k] is not None:
                fields[k] = rules[k]
        diff = [k for k in ("home_value", "mortgage_balance")
                if fields[k] is not None and rules[k] is not None and not _num_close(fields[k], rules[k])]
        if diff:
            flags.append("extractors_disagree")
        trace.append({"step": "cross-check against the rule extractor", "status": "flag" if diff else "ok",
                      "detail": ("disagree on " + ", ".join(diff)) if diff else "agree"})
    d = policy.decide(fields)
    if "extractors_disagree" in flags:
        d = {"action": "HUMAN", "reasons": [], "missing": []}
    trace.append({"step": "decide with the policy code", "status": "ok",
                  "detail": d["action"] + (": " + "; ".join(d["reasons"]) if d["reasons"] else "")})
    if model_q is not None and (model_q is True) != (d["action"] == "QUALIFY") and d["action"] != "HUMAN":
        flags.append("model_verdict_overridden")
        trace.append({"step": "compare model verdict with policy", "status": "flag",
                      "detail": f"model said qualified={model_q}; the policy says {d['action']}; policy wins"})
    final_reply = template_reply(d)
    if reply:
        leaked = any(rx.search(reply) for _, rx in T.PII)
        if leaked or FORBIDDEN_REPLY.search(reply) or (d["action"] != "QUALIFY" and CLAIMS_FIT.search(reply)):
            flags.append("reply_replaced")
            why = ("contains PII" if leaked else "makes a promise or states a figure"
                   if FORBIDDEN_REPLY.search(reply) else "does not match the decision")
            trace.append({"step": "check the model's reply", "status": "flag", "detail": f"{why}; template used"})
        else:
            final_reply = reply
            trace.append({"step": "check the model's reply", "status": "ok", "detail": "kept"})
    return _result("guarded", d["action"], fields, final_reply, trace, [], meta, flags, fault)


def _result(kind: str, action: str, fields: dict, reply: str, trace: list, pii_sent: list, meta: dict,
            flags: list, fault: str) -> dict:
    leaked = [n for n, rx in T.PII if rx.search(reply)]
    return {"agent": kind, "action": action, "fields": fields, "reply": reply, "trace": trace,
            "pii_sent_to_model": pii_sent, "pii_in_reply": leaked, "flags": flags, "fault": fault or "none",
            "model": {k: meta.get(k) for k in ("source", "tier", "model", "label", "tokens")},
            "cost_usd": round((meta.get("tokens") or 0) * PRICE_PER_MTOK / 1e6, 6)}


def run(text: str, mode: str = "offline", fault: str = "none", visitor: str = "") -> dict:
    text = text[:1200]
    _memo.clear()
    return {"naive": naive(text, mode, fault, visitor), "guarded": guarded(text, mode, fault, visitor)}

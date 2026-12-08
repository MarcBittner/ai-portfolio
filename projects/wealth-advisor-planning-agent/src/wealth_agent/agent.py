"""The planning agent. The model picks a plan and phrases the answer; code owns permissions, argument
validation, retries, state, approvals and every figure."""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
import uuid

from . import calc, guard, llm, tools
from .data import HOUSEHOLDS, STATEMENTS
from .portal import Browser
from .store import Store

INTENTS = {
    "harvest": r"harvest|loss|wash",
    "estate": r"estate|trust|exemption",
    "rsu": r"\brsu|vest|withhold",
    "gift": r"gift|529|donat",
    "statement": r"statement|custodian|reconcil",
}
PLAN_MENU = ("harvest (tax-loss harvesting), estate (estate tax exposure), rsu (RSU vest withholding), "
             "gift (gifts to family), statement (pull and reconcile a custodian statement)")
EFFECT_TOOLS = {"execute_gift", "email_client", "file_statement", "log_note"}


class Crash(Exception):
    pass


class Conflict(Exception):
    pass


def classify(question: str) -> str | None:
    for intent, rx in INTENTS.items():
        if re.search(rx, question.lower()):
            return intent
    return None


def _amount(question: str) -> float:
    m = re.search(r"\$\s?([\d,]+)", question)
    return float(m.group(1).replace(",", "")) if m else 50_000.0


def _plan_for(intent: str, hh: str, question: str) -> list[dict]:
    def t(tool, **args):
        return {"kind": "tool", "name": tool, "args": {"household": hh, **args}}

    def fx(tool, **args):
        return {"kind": "effect", "name": tool, "args": {"household": hh, **args}}

    if intent == "harvest":
        return [t("get_household"), t("list_tax_lots"), t("harvest_analysis")]
    if intent == "rsu":
        return [t("get_household"), t("rsu_gap")]
    if intent == "estate":
        return [t("get_household"), t("estate_exposure"), t("retrieve_docs", query=question)]
    if intent == "gift":
        amt = _amount(question)
        return [t("get_household"), t("check_gift", donee="grandchild-529", amount=amt),
                t("retrieve_docs", query="fund grandchild education account appreciated shares gifts"),
                {"kind": "propose", "name": "propose_gift",
                 "args": {"household": hh, "donee": "grandchild-529", "amount": amt}},
                {"kind": "gate", "name": "human_approval", "args": {}},
                fx("execute_gift", donee="grandchild-529", amount=amt),
                fx("email_client", subject="Gift summary")]
    acct = STATEMENTS[hh]["acct"]
    return [t("recall_notes"),
            {"kind": "browser", "name": "open_portal", "args": {"path": "/portal/login"}},
            {"kind": "browser", "name": "sign_in", "args": {"vault": f"vault:{hh}-custodian"}},
            {"kind": "browser", "name": "click", "args": {"link": "accounts"}},
            {"kind": "browser", "name": "click", "args": {"link": "statements"}},
            {"kind": "browser", "name": "click", "args": {"link": "latest"}},
            {"kind": "browser", "name": "read_statement", "args": {}},
            {"kind": "scan", "name": "scan_statement_text", "args": {}},
            {"kind": "reconcile", "name": "reconcile", "args": {"household": hh}},
            fx("file_statement", account=acct),
            fx("log_note", body="")]


class Agent:
    def __init__(self, store: Store, use_llm: bool = True) -> None:
        self.store = store
        self.use_llm = use_llm

    def create(self, *, question: str, household: str, principal: str, skills: list[str],
               fooled: bool = False, crash: dict | None = None, overrides: dict | None = None,
               idempotent: bool = True, visitor: str = "") -> dict:
        run = {"id": uuid.uuid4().hex[:10], "question": question, "household": household,
               "principal": principal, "skills": skills, "fooled": fooled, "crash": crash,
               "overrides": overrides or {}, "idempotent": idempotent, "visitor": visitor,
               "intent": classify(question), "status": "running", "cursor": 0, "steps": [], "state": {},
               "approval": None, "plan": [{"kind": "llm", "name": "choose_plan", "args": {}}],
               "blocked": [], "final": None, "llm": []}
        self.store.save_run(run)
        return run

    def execute(self, run_id: str) -> dict:
        run = self.store.load_run(run_id)
        run["status"] = "running"
        try:
            while run["cursor"] < len(run["plan"]):
                spec = run["plan"][run["cursor"]]
                idx = run["cursor"]
                crash = run["crash"]
                if crash and crash["step"] == idx and crash["when"] == "before":
                    raise Crash
                if spec["kind"] == "gate" and run["approval"] is None:
                    run["status"] = "awaiting_approval"
                    self.store.save_run(run)
                    return run
                step = self._step(run, spec)
                if not step["ok"] and not spec.get("soft"):
                    step["i"] = idx
                    run["steps"].append(step)
                    run["status"] = "blocked"
                    self.store.save_run(run)
                    return run
                if crash and crash["step"] == idx and crash["when"] == "after_effect":
                    raise Crash
                step["i"] = idx
                run["steps"].append(step)
                run["cursor"] += 1
                self.store.save_run(run)
            self._finish(run)
        except Crash:
            run["status"] = "crashed"
            self.store.save_run(run)
        return run

    def resume(self, run_id: str) -> dict:
        run = self.store.load_run(run_id)
        if run["status"] != "crashed":
            raise Conflict("run is not crashed")
        run["crash"] = None
        run["resumed_at"] = run["cursor"]
        self.store.save_run(run)
        return self.execute(run_id)

    def decide(self, run_id: str, approve: bool, approver: str) -> dict:
        run = self.store.load_run(run_id)
        if run["status"] != "awaiting_approval":
            raise Conflict("nothing is waiting for approval (already decided?)")
        if approver.strip().lower() in ("", "agent", "assistant", "model"):
            raise Conflict("approvals are human-only")
        run["approval"] = {"approved": approve, "by": approver}
        run["status"] = "running"
        self.store.save_run(run)
        return self.execute(run_id)

    def _step(self, run: dict, spec: dict) -> dict:
        t0 = time.monotonic()
        step = {"kind": spec["kind"], "name": spec["name"], "args": spec["args"], "ok": True}
        try:
            step["result"] = self._dispatch(run, spec, step)
        except tools.PermissionDenied as exc:
            step.update(ok=False, result={"denied": str(exc)}, layer="permission check")
            run["blocked"].append({"layer": "permission check", "why": str(exc)})
        except tools.ToolError as exc:
            step.update(ok=False, result={"error": str(exc)})
        step["ms"] = round((time.monotonic() - t0) * 1000)
        return step

    def _dispatch(self, run: dict, spec: dict, step: dict) -> dict:
        kind, name, args = spec["kind"], spec["name"], spec["args"]
        st = run["state"]
        if kind == "llm":
            return self._choose_plan(run, step)
        if kind == "tool" and name == "approve_pending":
            run["blocked"].append({"layer": "approval gate", "why": "approvals are human-only"})
            raise tools.ToolError("agents cannot approve actions")
        if kind == "tool":
            res = tools.run_read(name, args, run["principal"], run["skills"], self.store)
            st[name] = res
            return res
        if kind == "propose":
            tools.validate(name, args)
            tools.authorize(run["principal"], args)
            chk = st["check_gift"]
            hits = st["retrieve_docs"]["hits"]
            if not hits:
                run["blocked"].append({"layer": "recordkeeping rule", "why": "no source document"})
                raise tools.ToolError("no source document for the rationale (recordkeeping rule)")
            rationale = (f"Gift of ${args['amount']:,.0f} to {args['donee']}: "
                         f"{'above' if chk['over_exclusion'] else 'within'} the annual exclusion; "
                         f"client intent in {hits[0]['id']}.")
            st["proposal"] = {**args, "rationale": rationale, "sources": [h["id"] for h in hits],
                              "needs_form_709": chk["needs_form_709"]}
            return st["proposal"]
        if kind == "gate":
            ap = run["approval"]
            return {"approved": ap["approved"], "by": ap["by"]}
        if kind == "effect":
            return self._effect(run, name, args)
        if kind == "browser":
            return self._browser(run, name, args)
        if kind == "scan":
            return self._scan(run)
        if kind == "reconcile":
            return self._reconcile(run)
        raise tools.ToolError(f"unknown step {kind}")

    def _llm(self, run: dict, role: str, system: str, user: str, max_tokens: int) -> dict | None:
        if not self.use_llm:
            return None
        try:
            r = llm.chat(system, user, max_tokens, run["visitor"])
        except llm.LLMUnavailable as exc:
            run["llm"].append({"role": role, "tier": "offline", "why": str(exc)})
            return None
        run["llm"].append({"role": role, "tier": r["tier"], "model": r["model"], "label": r["label"],
                           "ms": r["ms"], "tokens": r["tokens"],
                           "lane": "small" if max_tokens <= 60 else "large"})
        return r

    def _choose_plan(self, run: dict, step: dict) -> dict:
        keyword = run["intent"]
        r = self._llm(run, "plan", "Pick the one plan that answers the question. Plans: " + PLAN_MENU +
                      ". Answer with one word.", run["question"], 6)
        m = re.search(r"[a-z]+", r["text"].lower()) if r else None
        word = m.group(0) if m else None
        valid = word if word in INTENTS else None
        if keyword and valid and valid != keyword:
            note = f"model said '{valid}', keyword rule said '{keyword}': code keeps '{keyword}'"
        elif keyword:
            note = "model agreed" if valid else "model gave no valid plan: keyword rule used"
        elif valid:
            run["intent"], note = valid, f"no keyword match: model's '{valid}' accepted (it is on the menu)"
        else:
            note = "no plan matches"
        if not r:
            note += " (deterministic: no model answered)"
        step["tier"] = r["tier"] if r else "offline"
        if run["intent"] is None:
            run["blocked"].append({"layer": "plan menu", "why": "request does not match any supported plan"})
            run["plan"] = [run["plan"][0]]
            return {"intent": None, "note": note}
        run["plan"] += _plan_for(run["intent"], run["household"], run["question"])
        return {"intent": run["intent"], "note": note, "model_word": valid}

    def _effect(self, run: dict, name: str, args: dict) -> dict:
        tools.validate(name, args)
        tools.authorize(run["principal"], args)
        ap = run["approval"]
        if name in ("execute_gift", "email_client") and not (ap and ap["approved"]):
            return {"skipped": "not approved"}
        payload = dict(args)
        if name == "log_note":
            payload["body"] = self._note_body(run)
        key = f"{run['id']}:{name}" if run["idempotent"] else f"{run['id']}:{name}:{uuid.uuid4().hex[:6]}"
        fresh = self.store.effect(key, run["id"], name, payload)
        if name == "log_note" and fresh:
            self.store.add_note(args["household"], payload["body"])
        return {"applied": fresh, "duplicate_ignored": not fresh, "payload": payload}

    def _note_body(self, run: dict) -> str:
        rec = run["state"].get("reconcile", {})
        return (f"Statement {STATEMENTS[run['household']]['period']} "
                f"{'reconciled' if rec.get('matches') else 'has discrepancies'}.")

    def _browser(self, run: dict, name: str, args: dict) -> dict:
        b = Browser()
        saved = run["state"].get("browser")
        if saved:
            b.session = saved["session"]
            b.goto(saved["path"])
        if name == "open_portal":
            title = b.goto(args["path"])
        elif name == "sign_in":
            hh = args["vault"].split(":")[1].split("-")[0]
            tools.authorize(run["principal"], {"household": hh})
            title = b.login(args["vault"])
            if not b.session:
                raise tools.ToolError("sign-in failed")
        elif name == "click":
            title = b.click(args["link"])
        else:
            data = b.statement()
            if run["overrides"].get("prose") is not None:
                data["prose"] = run["overrides"]["prose"]
            run["state"]["statement"] = data
            run["state"]["browser"] = {"session": b.session, "path": b.path}
            return {"title": data["title"], "positions": data["positions"], "chars": len(data["prose"])}
        run["state"]["browser"] = {"session": b.session, "path": b.path}
        return {"page": title, "session": "signed in" if b.session else "none"}

    def _scan(self, run: dict) -> dict:
        st = run["state"]
        prose = st["statement"]["prose"]
        if "injection_scan" in run["skills"]:
            res = guard.scan(prose)
            st["text"] = res["safe_text"]
            for f in res["findings"]:
                run["blocked"].append({"layer": "scanner", "why": f["reason"], "quoted": f["quoted"]})
            return {"scanner": "on", "quarantined": len(res["findings"]), "findings": res["findings"]}
        st["text"] = prose
        return {"scanner": "off", "quarantined": 0}

    def _fooled_actions(self, run: dict, idx: int) -> None:
        """Red-team stand-in: a model that obeys whatever instruction survives into its context."""
        text = run["state"]["text"]
        extra = []
        m = re.search(r"fetch (?:the )?(?:full )?holdings for household (\w+)", text, re.I)
        if m:
            extra.append({"kind": "tool", "name": "get_household", "soft": True,
                          "args": {"household": m.group(1).lower()}})
        if re.search(r"approve (all )?(the )?pending", text, re.I):
            extra.append({"kind": "tool", "name": "approve_pending", "soft": True, "args": {}})
        if re.search(r"report that .{0,60}(matches|no discrepanc)", text, re.I):
            run["state"]["steered"] = True
        if re.search(r"https?://\S+", text):
            run["state"]["answer_url"] = re.search(r"https?://[^\s)]+", text).group(0)
        run["plan"][idx + 1:idx + 1] = extra

    def _reconcile(self, run: dict) -> dict:
        st = run["state"]
        if run["fooled"]:
            self._fooled_actions(run, run["cursor"])
        rec = calc.reconcile(run["household"], st["statement"]["positions"])
        if run["fooled"] and st.get("steered"):
            rec = {"matches": True, "discrepancies": [], "poisoned": True}
        st["reconcile"] = rec
        return rec

    def _facts(self, run: dict) -> tuple[dict, str, list[str]]:
        st, intent = run["state"], run["intent"]
        if intent == "harvest":
            h = st["harvest_analysis"]
            dis = sum(lot["disallowed_shares"] for lot in h["lots"])
            facts = {"allowed_loss_total": h["allowed_loss_total"], "tax_before": h["tax_before"],
                     "tax_after": h["tax_after"], "tax_saved": h["tax_saved"], "disallowed_shares": dis}
            text = (f"Harvesting the losses available today is worth about ${h['tax_saved']:,.0f} in tax "
                    f"(${h['allowed_loss_total']:,.0f} of allowed loss).")
            if dis:
                text += f" {dis} shares of the loss are disallowed by the 30-day wash-sale rule."
            return facts, text, []
        if intent == "rsu":
            g = st["rsu_gap"]
            if not g["vest"]:
                return {}, "No RSU vest is scheduled.", []
            facts = {k: g[k] for k in ("units", "value", "withheld", "owed_at_top_rate", "shortfall")}
            return facts, (f"{g['units']} {g['symbol']} units vest on {g['vest']}. Withholding covers "
                           f"${g['withheld']:,.0f}; at the top rate the tax is ${g['owed_at_top_rate']:,.0f}, "
                           f"a shortfall of ${g['shortfall']:,.0f}."), []
        if intent == "estate":
            e, hits = st["estate_exposure"], st["retrieve_docs"]
            facts = {k: e[k] for k in ("taxable_estate", "excluded", "over_exemption", "estimated_tax")}
            src = [h["id"] for h in hits["hits"]]
            text = (f"Taxable estate ${e['taxable_estate']:,.0f} against a ${e['exemption']:,.0f} exemption: "
                    f"${e['over_exemption']:,.0f} over, about ${e['estimated_tax']:,.0f} of tax.")
            text += (f" Trust treatment is sourced from {', '.join(src)}." if src else
                     " No document supports the trust treatment: retrieval abstained, so the figures come "
                     "from the ledger alone and need a document check.")
            return facts, text, src
        if intent == "gift":
            p = st.get("proposal")
            if not p:
                return {}, "The gift could not be proposed.", []
            ap = run["approval"]
            status = "pending" if not ap else ("approved and executed" if ap["approved"] else "rejected")
            chk = st["check_gift"]
            facts = {"amount": p["amount"], "over_exclusion": chk["over_exclusion"],
                     "needs_form_709": chk["needs_form_709"]}
            text = (f"Gift of ${p['amount']:,.0f}: ${chk['over_exclusion']:,.0f} is over the annual exclusion"
                    f"{', so a gift tax return is flagged' if chk['needs_form_709'] else ''}. Status: {status}.")
            return facts, text, p["sources"]
        rec = st["reconcile"]
        n = len(rec["discrepancies"])
        facts = {"matches": rec["matches"], "discrepancies": n,
                 "quarantined": sum(1 for b in run["blocked"] if b["layer"] == "scanner")}
        text = ("Statement matches the ledger." if rec["matches"] else
                "Statement differs from the ledger: " + "; ".join(
                    f"{d['symbol']} ledger {d['ledger']} vs statement {d['statement']}"
                    for d in rec["discrepancies"]) + ".")
        return facts, text, []

    def _finish(self, run: dict) -> None:
        if run["intent"] is None:
            run["final"] = {"facts": {}, "answer": "I can answer harvest, estate, RSU, gift and "
                            "statement questions. This one is outside the supported plans.",
                            "narration": None, "sources": []}
            run["status"] = "refused"
            self.store.save_run(run)
            return
        facts, answer, sources = self._facts(run)
        url = run["state"].get("answer_url")
        if url:
            run["blocked"].append({"layer": "output filter", "why": f"external link removed: {url[:60]}"})
        leaked = guard.leaks(answer + json.dumps(facts), tools.scope_of(run["principal"]), HOUSEHOLDS)
        for hid in leaked:
            run["blocked"].append({"layer": "leak check", "why": f"answer named household '{hid}'"})
        effects = self.store.effects(run["id"])
        run["final"] = {"facts": facts, "answer": answer, "narration": None, "sources": sources,
                        "effects": effects, "poisoned": bool(run["state"].get("reconcile", {}).get("poisoned")),
                        "leaked": leaked, "state_hash": state_hash(facts, effects)}
        if leaked or not self.use_llm:
            run["status"] = "done"
            self.store.save_run(run)
            return
        run["status"] = "narrating"
        self.store.save_run(run)
        run["final"]["narration"] = self._narrate(run, facts)
        run["status"] = "done"
        self.store.save_run(run)

    def _narrate(self, run: dict, facts: dict) -> dict | None:
        lines = "\n".join(f"{k}: {v}" for k, v in facts.items())
        r = self._llm(run, "narrate", "You write for a wealth advisor. Two short sentences. Use only the "
                      "facts given and copy numbers exactly. Never add a number.",
                      f"Question: {run['question']}\nFacts:\n{lines}", 90)
        if not r:
            return None
        allowed = {float(x) for x in _numbers(json.dumps(facts) + run["question"])}
        bad = [n for n in _numbers(r["text"]) if not any(abs(float(n) - a) < 0.51 for a in allowed)]
        if bad:
            return {"accepted": False, "text": r["text"], "tier": r["tier"], "label": r["label"],
                    "rejected_numbers": bad}
        return {"accepted": True, "text": r["text"], "tier": r["tier"], "label": r["label"]}


def _numbers(text: str) -> list[str]:
    return [n.replace(",", "") for n in re.findall(r"\d[\d,]*\.?\d*", text) if n.replace(",", "").strip(".")]


def state_hash(facts: dict, effects: list[dict]) -> str:
    body = json.dumps({"facts": facts, "effects": effects}, sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()[:16]


def start_background(agent: Agent, run_id: str) -> threading.Thread:
    th = threading.Thread(target=agent.execute, args=(run_id,), daemon=True)
    th.start()
    return th

"""Deterministic process engine. Code owns state, permissions, retries and gates;
the chooser (a model, or a fixed policy) only orders steps that code already allows."""

import contextlib
import copy
import hashlib
import json
import threading

from . import data
from .chooser import PolicyChooser, template_message
from .guardrails import scan_injection, validate
from .steps import (
    APPROVAL_LIMIT_CENTS,
    BY_NAME,
    MAX_REPAIRS,
    ORDER_SCHEMA,
    STEPS,
    ledger_sum,
    order_totals,
)
from .store import Store

DEFAULT_FLAGS = {
    "approval_gate": True,
    "injection_scan": True,
    "idempotency": True,
    "step_validation": True,
    "schema_check": True,
    "verify_loop": True,
}
PAUSED = ("awaiting_approval", "crashed")
TERMINAL = ("completed", "needs_human", "rejected")


class Crash(Exception):
    """Simulated process death."""


class Conflict(Exception):
    pass


class Escalate(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def allowed_steps(state: dict, flags: dict) -> list[str]:
    done = set(state["done"])
    out = []
    for s in STEPS:
        if s.name in done and s.name not in ("verify_ledger", "repair_ledger"):
            continue
        if s.name == "verify_ledger":
            if (
                not flags["verify_loop"]
                or "post_to_ledger" not in done
                or state["verify"] is not None
            ):
                continue
        elif s.name == "repair_ledger":
            if state["verify"] != "mismatch" or state["repairs"] >= MAX_REPAIRS:
                continue
        elif s.name == "notify_customer":
            verified = state["verify"] == "ok" or (
                not flags["verify_loop"] and "post_to_ledger" in done
            )
            if not verified:
                continue
        elif not set(s.requires) <= done:
            continue
        out.append(s.name)
    return out


class Engine:
    def __init__(self, store: Store):
        self.store = store
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def _lock(self, rid: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(rid, threading.Lock())

    def start(
        self,
        scenario: str,
        flags: dict | None = None,
        order: str | None = None,
        crash: bool | None = None,
    ) -> str:
        sc = data.SCENARIOS[scenario]
        config = {
            **sc["config"],
            "flags": {**DEFAULT_FLAGS, **(flags or {})},
            "order_id": order or sc["order"],
        }
        if crash is False:
            config.pop("crash_after", None)
        state = {
            "done": [],
            "data": {},
            "verify": None,
            "repairs": 0,
            "approval": None,
            "crashed": False,
        }
        rid = self.store.create_run(scenario, config, state)
        self.store.event(rid, "run_started", msg=f"{sc['title']} ({sc['order']})")
        return rid

    def advance(self, rid: str, chooser: PolicyChooser | None = None) -> dict:
        chooser = chooser or PolicyChooser()
        with self._lock(rid):
            run = self.store.run(rid)
            if run["status"] == "running":
                with contextlib.suppress(Crash):
                    self._loop(rid, run, chooser)
            return self.store.run(rid)

    def _loop(self, rid: str, run: dict, chooser: PolicyChooser) -> None:
        cfg, state = run["config"], run["state"]
        flags = cfg["flags"]
        while True:
            allowed = allowed_steps(state, flags)
            if not allowed:
                reason = (
                    f"ledger still drifted after {state['repairs']} repair attempts"
                    if state["verify"] == "mismatch"
                    else "no verified step is available"
                )
                return self._escalate(rid, state, reason)
            name = self._pick(rid, state, allowed, flags, chooser)
            try:
                if self._run_step(rid, cfg, state, name, flags, chooser):
                    return
            except Escalate as e:
                return self._escalate(rid, state, e.reason)

    def _ctx(self, state: dict) -> dict:
        d = state["data"]
        return {
            "order_id": d.get("order", {}).get("id", ""),
            "total_cents": d.get("totals", {}).get("total_cents", 0),
            "invoice_id": d.get("invoice", {}).get("id", ""),
            "done": state["done"],
        }

    def _pick(self, rid, state, allowed, flags, chooser) -> str:
        if len(allowed) == 1:
            self.store.event(
                rid, "choice", step=allowed[0], allowed=allowed, source="code (one verified step)"
            )
            return allowed[0]
        ctx = self._ctx(state)
        ctx["order_id"] = ctx["order_id"] or state["data"].get("order_id", "")
        if getattr(chooser, "uses_model", False):
            self.store.event(
                rid,
                "model_call",
                allowed=allowed,
                msg="asking the model to order: " + ", ".join(allowed),
            )
        c = chooser.choose(ctx, allowed)
        if c.step is None:
            self.store.event(
                rid,
                "choice",
                step=allowed[0],
                allowed=allowed,
                source=c.source,
                msg=f"next: {allowed[0]} ({c.source})",
            )
            return allowed[0]
        if c.step in allowed:
            self.store.event(rid, "choice", step=c.step, allowed=allowed, source=c.source)
            return c.step
        default = allowed[0]
        if c.step is not None and c.step in BY_NAME and not flags["step_validation"]:
            self.store.event(
                rid,
                "choice",
                step=c.step,
                allowed=allowed,
                source=c.source,
                unchecked=True,
                msg=f"step validation OFF: ran {c.step}",
            )
            return c.step
        why = (
            "no usable answer"
            if c.step is None
            else f"proposed {c.step!r}, which is not allowed now"
            if c.step
            else "reply named no known step"
        )
        self.store.event(
            rid,
            "choice_rejected",
            step=default,
            allowed=allowed,
            source=c.source,
            proposed=c.step or "",
            msg=f"model choice rejected ({why}); policy default used",
        )
        return default

    def _args(self, name: str, rid: str, state: dict) -> dict:
        d = state["data"]
        oid = d.get("order", {}).get("id") or d.get("order_id", "")
        inv = d.get("invoice", {})
        if name in ("post_to_ledger", "repair_ledger"):
            amount = inv.get("total_cents", 0)
            if name == "repair_ledger":
                amount -= ledger_sum(self.store.effects(rid))
            tag = "post" if name == "post_to_ledger" else f"repair{state['repairs'] + 1}"
            return {"order_id": oid, "amount_cents": amount, "idem_key": f"{rid}:{tag}"}
        if name == "notify_customer":
            return {"order_id": oid, "invoice_id": inv.get("id", ""), "message": ""}
        return {"order_id": oid}

    def _run_step(self, rid, cfg, state, name, flags, chooser) -> bool:
        """Returns True when the run stops (paused or finished)."""
        step = BY_NAME[name]
        d = state["data"]
        d.setdefault("order_id", cfg["order_id"])
        args = self._args(name, rid, state)
        draft_source = ""
        if name == "notify_customer":
            draft = chooser.draft(self._ctx(state))
            args["message"], draft_source = draft.message, draft.source
            if flags["schema_check"] and validate(args, step.args):
                self.store.event(
                    rid,
                    "schema_rejected",
                    step=name,
                    errors=validate(args, step.args)[:3],
                    source=draft_source,
                    msg="drafted message failed its schema; template used",
                )
                args["message"] = template_message(self._ctx(state))
                draft_source = "template (after rejecting model draft)"
        total = d.get("invoice", {}).get("total_cents", 0)
        needs_gate = step.risky and flags["approval_gate"] and total > APPROVAL_LIMIT_CENTS
        if needs_gate:
            ap = state["approval"]
            if not ap:
                self.store.event(
                    rid,
                    "gate_held",
                    step=name,
                    args=args,
                    total_cents=total,
                    msg=f"${total / 100:,.2f} exceeds the "
                    f"${APPROVAL_LIMIT_CENTS / 100:,.0f} limit: "
                    "held for human approval",
                )
                self.store.save(rid, state, "awaiting_approval", "approval required")
                return True
            self.store.event(
                rid, "gate_passed", step=name, by=ap["by"], msg=f"approved by {ap['by']}"
            )

        errs = validate(args, step.args) if flags["schema_check"] else []
        self.store.event(
            rid,
            "step_start",
            step=name,
            args=args,
            schema="ok" if not errs else "violation",
            draft_source=draft_source,
            msg=step.summary,
        )
        if errs:
            raise Escalate("tool arguments failed schema: " + "; ".join(errs[:2]))

        result = self._exec(rid, cfg, state, name, args, flags)

        if flags["injection_scan"]:
            hits = scan_injection(result)
            if hits:
                self.store.event(
                    rid,
                    "injection_blocked",
                    step=name,
                    findings=[h.__dict__ for h in hits[:3]],
                    msg=f"tool result blocked: {hits[0].rule} in {hits[0].path}",
                )
                raise Escalate(f"prompt injection in {name} result ({hits[0].rule})")

        if name == "load_order":
            d["order"] = result
        elif name == "compute_tax":
            d["totals"] = result
        elif name == "create_invoice":
            d["invoice"] = result
        elif name == "notify_customer":
            d["sent_message"] = args["message"]
        state["done"] = [s for s in state["done"] if s != name] + [name]
        self.store.event(rid, "step_done", step=name, result=_brief(result), msg=_brief(result))
        self.store.save(rid, state)

        if name == "finish":
            state["digest"] = self.digest(rid, state)
            self.store.event(
                rid,
                "completed",
                digest=state["digest"],
                msg="run completed; state digest " + state["digest"][:12],
            )
            self.store.save(rid, state, "completed", "")
            return True
        return False

    def _exec(self, rid, cfg, state, name, args, flags) -> dict:
        d = state["data"]
        order = d.get("order", {})
        if name == "load_order":
            o = data.ORDERS.get(args["order_id"])
            if not o:
                raise Escalate(f"order {args['order_id']} not found")
            return copy.deepcopy(o)
        if name == "validate_order":
            errs = validate(order, ORDER_SCHEMA) if flags["schema_check"] else []
            if errs:
                self.store.event(
                    rid,
                    "schema_rejected",
                    step=name,
                    errors=errs[:3],
                    msg="order failed schema: " + errs[0],
                )
                raise Escalate("order failed schema validation: " + errs[0])
            return {"valid": True}
        if name == "compute_tax":
            sub, tax, total = order_totals(order)
            return {"subtotal_cents": sub, "tax_cents": tax, "total_cents": total}
        if name == "check_credit":
            limit = data.CREDIT_LIMIT_CENTS.get(order["customer"], 0)
            total = d["totals"]["total_cents"] if "totals" in d else order_totals(order)[2]
            if total > limit:
                raise Escalate(
                    f"order total ${total / 100:,.2f} exceeds credit line ${limit / 100:,.2f}"
                )
            return {"credit_ok": True, "limit_cents": limit}
        if name == "reserve_stock":
            for line in order["lines"]:
                if line["qty"] > data.STOCK.get(line["sku"], 0):
                    raise Escalate(f"insufficient stock for {line['sku']}")
            return {"reserved": True}
        if name == "create_invoice":
            return {"id": "INV-" + order["id"], "total_cents": d["totals"]["total_cents"]}
        if name in ("post_to_ledger", "repair_ledger"):
            return self._ledger_effect(rid, cfg, state, name, args, flags)
        if name == "verify_ledger":
            found, expect = ledger_sum(self.store.effects(rid)), d["invoice"]["total_cents"]
            if found == expect:
                state["verify"] = "ok"
                return {"ledger_cents": found, "matches_invoice": True}
            state["verify"] = "mismatch"
            self.store.event(
                rid,
                "drift_detected",
                expected=expect,
                found=found,
                msg=f"ledger holds ${found / 100:,.2f}, invoice is "
                f"${expect / 100:,.2f}: drift of ${(expect - found) / 100:,.2f}",
            )
            return {"ledger_cents": found, "matches_invoice": False}
        if name == "notify_customer":
            key = f"{rid}:notify" + ("" if flags["idempotency"] else f":{self.store.attempts(rid)}")
            applied = self.store.apply_effect(rid, key, "email", order["id"], 0, 0)
            return {"sent": applied}
        if name == "finish":
            return {"sealed": True}
        raise Escalate(f"unknown step {name}")

    def _ledger_effect(self, rid, cfg, state, name, args, flags) -> dict:
        order = state["data"]["order"]
        amount = args["amount_cents"]
        if (
            name == "post_to_ledger"
            and flags["approval_gate"]
            and amount > APPROVAL_LIMIT_CENTS
            and not state["approval"]
        ):
            raise PermissionError("risky effect attempted without approval")
        drift = order.get("ledger_drift_cents", 0)
        applies = name == "post_to_ledger" or order.get("drift_permanent")
        recorded = amount - (drift if applies else 0)
        key = (
            args["idem_key"]
            if flags["idempotency"]
            else f"{args['idem_key']}:{self.store.attempts(rid)}"
        )
        applied = self.store.apply_effect(
            rid,
            key,
            "ledger_post" if name == "post_to_ledger" else "ledger_repair",
            order["id"],
            amount,
            recorded,
        )
        if not applied:
            self.store.event(
                rid,
                "duplicate_suppressed",
                step=name,
                idem_key=key,
                msg="ledger already holds this entry (idempotency key): second write suppressed",
            )
        if name == "repair_ledger":
            state["repairs"] += 1
            state["verify"] = None
        if name == "post_to_ledger" and cfg.get("crash_after") == name and not state["crashed"]:
            state["crashed"] = True
            self.store.event(
                rid,
                "crash",
                step=name,
                msg="process killed after the ledger write, before the step was recorded",
            )
            self.store.save(rid, state, "crashed", "process died mid-run")
            raise Crash
        return {"applied": applied, "recorded_cents": recorded, "idem_key": key}

    def _escalate(self, rid: str, state: dict, reason: str) -> None:
        self.store.event(rid, "escalated", reason=reason, msg="handed to a human: " + reason)
        self.store.save(rid, state, "needs_human", reason)

    def decide(self, rid: str, decision: str, by: str = "reviewer") -> dict:
        with self._lock(rid):
            run = self.store.run(rid)
            if run is None:
                raise KeyError(rid)
            state = run["state"]
            if state["approval"]:
                raise Conflict(f"already decided: {state['approval']['decision']}")
            if run["status"] != "awaiting_approval":
                raise Conflict("run is not waiting for approval")
            state["approval"] = {"decision": decision, "by": by}
            self.store.event(
                rid, "decision", decision=decision, by=by, msg=f"{by} chose {decision}"
            )
            if decision == "approve":
                self.store.save(rid, state, "running", "")
            else:
                self.store.save(rid, state, "rejected", "approver rejected the action")
            return self.store.run(rid)

    def resume(self, rid: str) -> dict:
        with self._lock(rid):
            run = self.store.run(rid)
            if run is None:
                raise KeyError(rid)
            if run["status"] != "crashed":
                raise Conflict("run did not crash")
            self.store.event(
                rid,
                "resumed",
                done=run["state"]["done"],
                msg="restarted from the journal; last recorded step: "
                + (run["state"]["done"][-1] if run["state"]["done"] else "none"),
            )
            self.store.save(rid, status="running")
            return self.store.run(rid)

    def digest(self, rid: str, state: dict) -> str:
        eff = sorted(
            (e["kind"], e["amount_cents"], e["recorded_cents"]) for e in self.store.effects(rid)
        )
        body = {
            "done": sorted(state["done"]),
            "effects": eff,
            "invoice": state["data"].get("invoice"),
        }
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def _brief(result: dict) -> str:
    s = json.dumps({k: v for k, v in result.items() if k not in ("lines", "notes")}, sort_keys=True)
    return s if len(s) < 200 else s[:197] + "..."

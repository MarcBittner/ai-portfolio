"""Offline eval on hand-labelled cases: a regression guard, not a benchmark. Labels are written by hand, not generated from the code under test."""
from __future__ import annotations

import copy
import json
import sys
from typing import Any

from .diagnose import diagnose
from .engine import run_call
from .extract import keyword_features
from .flow import FEATURES, build_flow, lint, normalise_features

EXPECT_DIAG: dict[tuple[str, str], set[tuple[str, bool]]] = {
    ("healthy", "naive"): set(), ("healthy", "hardened"): set(),
    ("token_expired", "naive"): {("token_expired", False)}, ("token_expired", "hardened"): {("token_expired", True)},
    ("rate_limited", "naive"): {("rate_limited", False)}, ("rate_limited", "hardened"): {("rate_limited", True)},
    ("slow_payment", "naive"): {("duplicate_charge", False)}, ("slow_payment", "hardened"): {("payment_timeout", True)},
    ("field_renamed", "naive"): {("schema_drift", False)}, ("field_renamed", "hardened"): {("schema_drift", True)},
    ("dirty_account_id", "naive"): {("id_format_mismatch", False)}, ("dirty_account_id", "hardened"): {("id_format_mismatch", True)},
}
EXPECT_VERDICT = {
    ("healthy", "naive"): "correct", ("healthy", "hardened"): "correct",
    ("token_expired", "naive"): "failed safe", ("token_expired", "hardened"): "correct",
    ("rate_limited", "naive"): "failed safe", ("rate_limited", "hardened"): "correct",
    ("slow_payment", "naive"): "wrong", ("slow_payment", "hardened"): "correct",
    ("field_renamed", "naive"): "wrong", ("field_renamed", "hardened"): "failed safe",
    ("dirty_account_id", "naive"): "failed safe", ("dirty_account_id", "hardened"): "correct",
}


def _api(seq: int, op: str, status: int, account: str = "10042", note: str = "", response: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"seq": seq, "kind": "api", "op": op, "status": status, "request": {"account": account}, "note": note,
            "response": response if response is not None else {"balance_due": 1.0, "account": account}}


HAND_LOGS: list[tuple[str, list[dict[str, Any]], set[tuple[str, bool]]]] = [
    ("unpadded id that is simply unknown is not an id-format fault", [_api(1, "billing.balance", 404, "10042")], set()),
    ("one 429 then success is a handled rate limit",
     [_api(1, "billing.balance", 429), _api(2, "billing.balance", 200)], {("rate_limited", True)}),
    ("401 on the token-less retry that still fails is unhandled",
     [_api(1, "crm.lookup", 401), _api(2, "crm.lookup", 401)], {("token_expired", False)}),
]
REQ_CASES = [
    ("Callers enter an account number, we look the account up in the CRM and read back the balance.", {"account_lookup", "balance"}),
    ("Let customers pay their bill by card. Log the payment on the CRM account.", {"account_lookup", "balance", "payment", "crm_note"}),
    ("We never take payment by phone. Just tell them the amount due after they enter their account number.", {"account_lookup", "balance"}),
    ("Outside business hours offer a callback and create it in the CRM.", {"hours_routing", "callback"}),
    ("We do not want callbacks. During business hours send callers to the queue.", {"hours_routing"}),
    ("Identify the caller by account number and transfer to an agent.", {"account_lookup"}),
    ("Take a card payment after the caller hears the balance; payment must never be charged twice.", {"account_lookup", "balance", "payment", "crm_note"}),
    ("After hours play a message and hang up. No payments.", {"hours_routing"}),
    ("Callers should be able to settle their invoice with a Visa.", {"account_lookup", "balance", "payment", "crm_note"}),
]


def _mutations(flow: dict[str, Any]) -> list[tuple[str, dict[str, Any], str]]:
    def mut(fn: Any) -> dict[str, Any]:
        f = copy.deepcopy(flow)
        fn(f["nodes"])
        return f
    return [
        ("billing call loses its error branch", mut(lambda n: n["pay_bal"].pop("on_error")), "api_no_error_branch"),
        ("payment loses its idempotency key", mut(lambda n: n["pay_api"].pop("idempotency")), "payment_no_idempotency"),
        ("payment is reachable without a confirmation", mut(lambda n: n["pay_check"]["branches"].update(yes="pay_api")), "payment_no_confirm"),
        ("menu points at a missing node", mut(lambda n: n["menu"]["branches"].update({"1": "nowhere"})), "dangling_target"),
        ("menu loses its invalid-key branch", mut(lambda n: n["menu"].pop("invalid")), "menu_no_invalid"),
        ("greeting loops back to itself forever", mut(lambda n: n["greet"].update(next="greet")), "no_terminal_path"),
    ]


def _prf(tp: int, fp: int, fn: int) -> dict[str, Any]:
    return {"precision": round(tp / (tp + fp), 2) if tp + fp else 1.0, "recall": round(tp / (tp + fn), 2) if tp + fn else 1.0, "cases": tp + fn}


def run() -> dict[str, Any]:
    wrong: list[dict[str, str]] = []
    diag_ok = verdict_ok = 0
    cls: dict[str, list[int]] = {}
    for (sc, pol), want in EXPECT_DIAG.items():
        res = run_call(build_flow(FEATURES), sc, pol)
        d = diagnose(res["events"], res["charges"])
        got = {(f["code"], f["handled"]) for f in d["findings"]}
        diag_ok += got == want
        verdict_ok += res["verdict"]["label"] == EXPECT_VERDICT[(sc, pol)]
        if got != want:
            wrong.append({"case": f"{sc}/{pol}", "expected": str(sorted(want)), "got": str(sorted(got))})
        if res["verdict"]["label"] != EXPECT_VERDICT[(sc, pol)]:
            wrong.append({"case": f"{sc}/{pol} verdict", "expected": EXPECT_VERDICT[(sc, pol)], "got": res["verdict"]["label"]})
        for c, _ in want | got:
            t = cls.setdefault(c, [0, 0, 0])
            t[0] += (c, True) in want & got or (c, False) in want & got
            t[1] += len([x for x in got - want if x[0] == c])
            t[2] += len([x for x in want - got if x[0] == c])
    for name, ev, want in HAND_LOGS:
        d = diagnose(ev, [])
        got = {(f["code"], f["handled"]) for f in d["findings"]}
        diag_ok += got == want
        if got != want:
            wrong.append({"case": name, "expected": str(sorted(want)), "got": str(sorted(got))})
    n_diag = len(EXPECT_DIAG) + len(HAND_LOGS)

    full = build_flow(FEATURES)
    lint_ok = lint_n = 0
    lint_cls: dict[str, list[int]] = {}
    for name, f, code in _mutations(full):
        codes = {x["code"] for x in lint(f)}
        lint_n += 1
        hit = code in codes
        lint_ok += hit
        t = lint_cls.setdefault(code, [0, 0])
        t[0] += hit
        t[1] += 1
        if not hit:
            wrong.append({"case": f"lint: {name}", "expected": code, "got": ",".join(sorted(codes))})
    clean = 0
    subsets = [normalise_features(FEATURES[: i + 1]) for i in range(len(FEATURES))] + [["hours_routing", "callback"], ["account_lookup"]]
    for fs in subsets:
        errs = [x for x in lint(build_flow(fs)) if x["severity"] == "error"]
        clean += not errs
        if errs:
            wrong.append({"case": f"generated flow {fs}", "expected": "no lint errors", "got": errs[0]["code"]})

    tp = fp = fn = 0
    per: dict[str, list[int]] = {f: [0, 0, 0] for f in FEATURES}
    exact = 0
    for text, want_f in REQ_CASES:
        want_n = set(normalise_features(want_f))
        got_f = set(keyword_features(text))
        exact += got_f == want_n
        for f in FEATURES:
            per[f][0] += f in got_f and f in want_n
            per[f][1] += f in got_f and f not in want_n
            per[f][2] += f not in got_f and f in want_n
        if got_f != want_n:
            wrong.append({"case": f"requirements: {text[:50]}", "expected": str(sorted(want_n)), "got": str(sorted(got_f))})
    for v in per.values():
        tp, fp, fn = tp + v[0], fp + v[1], fn + v[2]
    gate = (diag_ok == n_diag and verdict_ok == len(EXPECT_VERDICT) and lint_ok == lint_n and clean == len(subsets)
            and exact >= len(REQ_CASES) - 1)
    return {
        "diagnosis": {"exact": diag_ok, "cases": n_diag, "classes": {k: _prf(*v) for k, v in sorted(cls.items())}},
        "verdicts": {"exact": verdict_ok, "cases": len(EXPECT_VERDICT)},
        "lint": {"caught": lint_ok, "mutations": lint_n, "generated_clean": clean, "generated": len(subsets),
                 "classes": {k: {"caught": v[0], "cases": v[1]} for k, v in sorted(lint_cls.items())}},
        "requirements": {"exact": exact, "cases": len(REQ_CASES), "micro": _prf(tp, fp, fn),
                         "classes": {k: _prf(*v) for k, v in per.items()}, "scored": "keyword baseline; the model path is not scored (not reproducible)"},
        "wrong": wrong,
        "gate": {"pass": gate, "rule": "diagnosis, verdicts, lint exact; every generated flow lints clean; requirements at most 1 miss"},
    }


if __name__ == "__main__":
    out = run()
    print(json.dumps(out, indent=1))
    sys.exit(0 if out["gate"]["pass"] else 1)

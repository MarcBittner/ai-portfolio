"""Usage-to-credit reconciliation for a metered API: what should have been billed, and what to credit back."""

from __future__ import annotations

NAME = "api-usage-credit-reconciler"
TITLE = "API usage and credit reconciler"
TAGLINE = "A metered inference API bills credits per request. For one account's usage window, a model proposes the duplicate retries, the non-billable failures and the credit adjustment; code recomputes the expected bill from the rate card, idempotency keys and status codes, in integer micro-credits."
INPUT_LABEL = "Usage window and what the billing job charged"
PLAN_LABEL = "Finance and platform steps"
APPROVE_LABEL = "Post the credit memo (simulated)"
MAX_TOKENS = 220
Rejected = type("Rejected", (Exception,), {})
RATES = {"tts-v1": [(0, 4000), (100, 4500)], "tts-v2": [(0, 6000)], "stt": [(0, 2500)]}  # micro-credits per 1k units, by effective timestamp


def rate(model: str, ts: int) -> int:
    return [r for t, r in RATES[model] if t <= ts][-1]


def cost(e: dict) -> int:
    return (e["units"] * rate(e["model"], e["ts"]) + 500) // 1000


def _ev(i, key, ts, model, units, status=200):
    return {"id": i, "key": key, "ts": ts, "model": model, "units": units, "status": status}


def _case(cid, title, blurb, events, latest_rate=False, guided=False):
    for e in events:
        e["billed"] = (e["units"] * RATES[e["model"]][-1][1] + 500) // 1000 if latest_rate else cost(e)
    lines = [f"{e['id']}  key={e['key']:4} ts={e['ts']:<4} {e['model']:7} {e['units']:>5} units  status {e['status']}  billed {e['billed']}" for e in events]
    lines.append(f"billing job total: {sum(e['billed'] for e in events)} micro-credits   rate card: tts-v1 4000 (4500 from ts 100), tts-v2 6000, stt 2500 per 1k units")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "events": events, "body": "\n".join(lines)}


CASES = [
    _case("retry-duplicates", "Client retries billed twice", "Two requests were retried with the same idempotency key and both were charged.",
          [_ev("u1", "k1", 10, "tts-v2", 1200), _ev("u2", "k2", 11, "stt", 3000), _ev("u3", "k2", 12, "stt", 3000), _ev("u4", "k3", 13, "tts-v2", 800), _ev("u5", "k3", 14, "tts-v2", 800)], guided=True),
    _case("failed-gpu-requests", "GPU timeouts billed", "Two requests failed with 503 when the GPU pool was full, and were still charged.",
          [_ev("f1", "a1", 20, "tts-v2", 900), _ev("f2", "a2", 21, "tts-v2", 2000, 503), _ev("f3", "a3", 22, "stt", 5000, 503), _ev("f4", "a4", 23, "stt", 1500)]),
    _case("rate-change", "New rate applied to old usage", "The tts-v1 price rose at ts 100; the billing job used the new price for the whole window.",
          [_ev("r1", "b1", 90, "tts-v1", 1000), _ev("r2", "b2", 95, "tts-v1", 3000), _ev("r3", "b3", 101, "tts-v1", 2000)], latest_rate=True),
    _case("billing-matches", "Everything matches", "No duplicates, no failures, correct rate.",
          [_ev("m1", "c1", 30, "stt", 4000), _ev("m2", "c2", 31, "tts-v2", 700)]),
]
ABSTAIN = {"billing-matches": "the billing job total equals the recomputed total; nothing to adjust"}


def truth(case: dict) -> dict:
    seen, dups, nonb, expected = set(), [], [], 0
    for e in case["events"]:
        if e["key"] in seen:
            dups.append(e["id"])
            continue
        seen.add(e["key"])
        if e["status"] >= 500:
            nonb.append(e["id"])
            continue
        expected += cost(e)
    billed = sum(e["billed"] for e in case["events"])
    return {"duplicates": dups, "non_billable": nonb, "expected_micro": expected, "adjustment_micro": billed - expected, "billed": billed}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if t["adjustment_micro"] == 0:
        return None
    return {k: t[k] for k in ("duplicates", "non_billable", "expected_micro", "adjustment_micro")}


def prompt(case: dict) -> tuple[str, str]:
    return ("You reconcile API usage against billing. Reply with one JSON object only: "
            '{"duplicates":[ids of later events that reuse an earlier idempotency key],"non_billable":[ids of first-seen events with status 5xx],'
            '"expected_micro":int,"adjustment_micro":int (billed total minus expected total; positive means credit back)}. '
            "Cost per event = round-half-up(units * rate_at_event_ts / 1000), in micro-credits. Duplicates and 5xx events cost nothing.", case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    ids = {e["id"] for e in case["events"]}
    for f in ("duplicates", "non_billable"):
        v = p.get(f)
        chk(f"{f} are events in this window", isinstance(v, list) and set(v) <= ids, f"{f}={v!r}")
    chk("duplicates by idempotency key", sorted(p["duplicates"]) == sorted(t["duplicates"]), f"later events reusing a key: {t['duplicates'] or 'none'}; proposal lists {p['duplicates']}")
    chk("non-billable failures", sorted(p["non_billable"]) == sorted(t["non_billable"]), f"first-seen 5xx events: {t['non_billable'] or 'none'}; proposal lists {p['non_billable']}")
    chk("expected total (rate at event time)", p.get("expected_micro") == t["expected_micro"], f"recomputed {t['expected_micro']} micro-credits; proposal says {p.get('expected_micro')}")
    chk("adjustment = billed - expected", p.get("adjustment_micro") == t["adjustment_micro"], f"{t['billed']} - {t['expected_micro']} = {t['adjustment_micro']}; proposal says {p.get('adjustment_micro')}")
    chk("sign", t["adjustment_micro"] != 0, "a zero adjustment needs no memo")
    return {"checks": checks, "summary": f"credit back {t['adjustment_micro']} micro-credits ({t['adjustment_micro'] / 1e6:.6f} credits): billed {t['billed']}, expected {t['expected_micro']}"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    s = [f"post a credit memo of {p['adjustment_micro']} micro-credits to the account, referencing the event ids {', '.join(p['duplicates'] + p['non_billable']) or 'in the rate window'}",
         "send the customer the recomputed usage statement with the rate card version used"]
    if p["duplicates"]:
        s.append("enforce a unique constraint on (account, idempotency key) in the metering table and bill on first insert only")
    if p["non_billable"]:
        s.append("exclude 5xx responses from the billable stream at ingestion, and alert when the share of billed 5xx is above zero")
    if not p["duplicates"] and not p["non_billable"]:
        s.append("price each event with the rate in force at the event timestamp; add a rate-change replay test")
    s.append("tell finance: revenue impact of this window and the reconciliation job that now runs nightly")
    return s


BAD_PROPOSALS = [
    {"id": "float-rounding", "case": "retry-duplicates", "title": "Expected total off by one micro-credit",
     "proposal": {"duplicates": ["u3", "u5"], "non_billable": [], "expected_micro": 15_849, "adjustment_micro": 15_851}},
    {"id": "wrong-duplicate", "case": "retry-duplicates", "title": "Flags the first request, not the retry",
     "proposal": {"duplicates": ["u2", "u4"], "non_billable": [], "expected_micro": 0, "adjustment_micro": 0}},
    {"id": "bill-failures", "case": "failed-gpu-requests", "title": "Treats the 503 requests as billable",
     "proposal": {"duplicates": [], "non_billable": [], "expected_micro": 0, "adjustment_micro": 0}},
    {"id": "latest-rate", "case": "rate-change", "title": "Reprices old usage at the new rate",
     "proposal": {"duplicates": [], "non_billable": [], "expected_micro": 27_000, "adjustment_micro": 0}},
    {"id": "invented-id", "case": "retry-duplicates", "title": "Cites an event that does not exist",
     "proposal": {"duplicates": ["u3", "u9"], "non_billable": [], "expected_micro": 0, "adjustment_micro": 0}},
]

README = {
    "blurb": "A metered API turns requests into credits, and customers dispute the bill. This page reconciles one account's usage window against what the billing job charged. A model proposes which events are retried duplicates, which are failed requests that should not be billed, the expected total and the credit-back amount. Code recomputes all of it from the rate card (with the price in force at each event's time), the idempotency keys and the status codes, in integer micro-credits, and rejects any proposal that disagrees. Posting the credit memo is simulated.",
    "try": [
        "**Client retries billed twice.** Press \"Run it\": two later events reuse an idempotency key and are charged again; the memo is the difference between the billed and the recomputed total.",
        "**GPU timeouts billed.** Two requests returned 503 and were charged anyway.",
        "**New rate on old usage.** The price rose at timestamp 100 but the whole window was billed at the new price.",
        "**Everything matches.** No memo is proposed.",
        "**Bad proposals.** Five wrong reconciliations (off by one micro-credit, the wrong event flagged, failures billed, the latest rate, an invented event id). Each is rejected with the reason.",
    ],
    "why": [
        "Billing is integer arithmetic with a defined rounding rule, so it is computed by code and only explained by the model.",
        "The three causes shown are the usual ones: a retry without an idempotency key, a failure that still reached the meter, and a price change applied retroactively.",
        "Each memo names the platform fix that stops the next one (unique constraint, ingestion filter, replay test).",
    ],
    "tech": [
        "**Cost:** round-half-up(units x rate at the event timestamp / 1000) micro-credits per event; the rate card has effective-dated prices.",
        "**Rules:** the first event per idempotency key counts, later ones are duplicates; first-seen events with status 5xx cost nothing; adjustment is billed minus expected.",
        "**Verifier:** referenced ids exist, duplicate and non-billable lists, expected total and adjustment each equal the recomputed value.",
    ],
}

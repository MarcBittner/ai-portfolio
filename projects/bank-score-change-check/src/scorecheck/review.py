"""The before-and-after check for a score change, and the reasons behind one decision. Code decides."""
from .data import applicants
from .model import CANDIDATES, TODAY, fit, measure, predict

LABEL = {
    "deposits": ("Pay deposits in 60 days", "money came in less often than usual"),
    "avg_balance": ("Average balance", "the account balance ran low"),
    "overdraft_days": ("Days overdrawn in 60 days", "the account was overdrawn"),
    "low_days": ("Days under $50 in the last 30", "there were many days with under $50 left"),
    "pay_swing": ("How much pay varies", "pay amounts changed a lot from one deposit to the next"),
    "since_pay": ("Days since last pay", "it had been a while since the last pay deposit"),
    "prior_repaid": ("Loans repaid here before", "there is little repayment history with us"),
    "area_index": ("Home area income index", "of the income level of the home area"),
    "overdraft_after": ("Overdraft days after the request", "the account was later overdrawn"),
}
AFTER_REQUEST = {"overdraft_after"}


def names_for(inputs):
    bad = [i for i in inputs if i not in CANDIDATES]
    if bad:
        raise ValueError(f"inputs: unknown input {bad[0]!r}")
    return TODAY + tuple(c for c in CANDIDATES if c in inputs)


def check(inputs):
    names = names_for(inputs)
    old, new = measure(TODAY), measure(names)
    late = [LABEL[n][0] for n in names if n in AFTER_REQUEST]
    gates = [
        ("Uses only what was known on the request day", not late,
         "reads the future: " + ", ".join(late) if late else "every input ends the day before", "no later data"),
        ("Ranks risk better than today's score", new["auc"] - old["auc"] >= 0.01,
         f"AUC {new['auc']:.3f} against {old['auc']:.3f}", "at least +0.010"),
        ("Fewer bad loans at the same approval rate", new["bad_rate"] < old["bad_rate"],
         f"{new['bad_rate']:.1%} against {old['bad_rate']:.1%}", "lower than today"),
        ("Stays steady in later months", new["psi"] <= 0.10, f"PSI {new['psi']:.3f}", "0.100 or less"),
        ("Treats both groups alike", new["fair"] >= 0.80,
         f"approval ratio {new['fair']:.2f}", "0.80 or more"),
    ]
    passed = all(g[1] for g in gates)
    right = round(new["auc"] * 100)
    return {
        "inputs": list(names),
        "verdict": "PASSES: may be tried on members" if passed else "HOLD: today's score stays",
        "passed": passed,
        "gates": [{"name": n, "ok": o, "value": v, "limit": lim} for n, o, v, lim in gates],
        "plain": [
            (f"Take one loan that was repaid and one that was not: this score puts the repaid one higher "
            f"{right} times in 100, today's score {round(old['auc'] * 100)} times."),
            (f"That number leaves out how many to approve and who is turned down: {new['unfunded_share']:.0%} of "
            "test applicants were never funded, so nothing is known about how they would have repaid."),
        ],
        "months": new["months"],
        "months_today": old["months"],
        "approval": {g: round(v, 3) for g, v in new["approval"].items()},
    }


def adds():
    """What each new input gives on its own, on top of today's three."""
    base = measure(TODAY)
    out = []
    for c in CANDIDATES:
        m = measure(TODAY + (c,))
        out.append({"id": c, "label": LABEL[c][0], "auc_gain": round(m["auc"] - base["auc"], 3),
                    "fair": round(m["fair"], 2), "after_request": c in AFTER_REQUEST})
    return {"today": [LABEL[n][0] for n in TODAY], "today_auc": round(base["auc"], 3), "inputs": out}


def _side(names, a):
    m = fit(names)
    p = predict(m, a)
    pushes = sorted(
        ((w * (a["f"][n] - u) / s, n) for n, w, u, s in zip(m["names"], m["w"][1:], m["mu"], m["sd"])),
        reverse=True,
    )
    approved = p < measure(names)["cut"]
    reasons = [LABEL[n][1] for push, n in pushes if push > 0.05][:3]
    return {"score": round((1 - p) * 100), "approved": approved, "needs": round((1 - measure(names)["cut"]) * 100), "reasons": reasons, "top": [n for _, n in pushes[:3]]}


def sample_ids():
    """Four test applicants: two the full honest change flips each way, one approved, one declined by both."""
    full = TODAY + ("low_days", "pay_swing", "since_pay", "prior_repaid")
    old, new, om, nm = measure(TODAY), measure(full), fit(TODAY), fit(full)
    found = {}
    for a in applicants():
        if a["month"] < 9:
            continue
        key = (predict(om, a) < old["cut"], predict(nm, a) < new["cut"])
        found.setdefault(key, a["id"])
        if len(found) == 4:
            break
    return [found[k] for k in sorted(found)]


def applicant(ident, inputs):
    names = names_for([i for i in inputs if i not in AFTER_REQUEST])
    a = applicants()[ident]
    today, new = _side(TODAY, a), _side(names, a)
    said = "; ".join(new["reasons"]) or "nothing stands out against them"
    words = {
        "member": ("Your request can be shown to lenders." if new["approved"]
                   else f"We cannot list this request yet, because {said}."),
        "lender": f"Score {new['score']} of 100. Main points against: {said}. A score is a chance, not a promise.",
        "legal": ("Decision: " + ("list" if new["approved"] else "decline") + ". Inputs that weighed most: "
                  + ", ".join(LABEL[n][0] for n in new["top"]) + ". Group marker is not an input."),
    }
    return {
        "id": ident,
        "today": today,
        "new": new,
        "words": words,
        "seen": {LABEL[n][0]: round(a["f"][n], 2) for n in names},
        "deposits": [{"day": d, "amount": amt} for d, amt, _ in a["feed"] if d < 0 and amt > 0][-5:],
    }

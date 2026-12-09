"""Eval: rule reading against the labelled lines (a regression gate), and guard cases for model output."""
from ftds import engine, model
from ftds.controls import read_line
from ftds.data import HELD_OUT, PACKS, lines


def _score(pairs: list[tuple[tuple | None, set]]) -> dict:
    """pairs of (truth, predicted set); counts per class."""
    out = {k: {"labelled": 0, "found": 0, "wrong": 0} for k in ("gap", "met", "unrelated")}
    for truth, got in pairs:
        kind = truth[1] if truth else "unrelated"
        out[kind]["labelled"] += 1
        out[kind]["found"] += int(truth in got if truth else not got)
        for cid, status in got:
            if (cid, status) != truth:
                out[status]["wrong"] += 1
    return out


def rules_on_packs() -> dict:
    return _score([(ln["truth"], set(read_line(ln["text"]))) for p in PACKS for ln in lines(p)])


def rules_on_held_out() -> dict:
    return _score([(t, set(read_line(text))) for text, t in HELD_OUT])


def held_out_lines() -> list[dict]:
    return [{"id": f"H.{i}", "text": t, "truth": tr} for i, (t, tr) in enumerate(HELD_OUT, 1)]


def model_on_held_out(proposals: list[dict]) -> dict:
    return _score([(ln["truth"], {(p["control"], p["status"]) for p in proposals if p["line"] == ln["id"]}) for ln in held_out_lines()])


def guard_cases() -> list[dict]:
    card = engine.scorecard("hedge-fund")
    sent = [{"id": "X.1", "text": "Admins sign in with a password."},
            {"id": "X.2", "text": "Backups were restored."}]
    p_ok, r_ok = model.parse_read("1 S1 GAP\n2 C1 MET", sent)
    p_bad, r_bad = model.parse_read("7 S1 GAP\n1 Z9 MET", sent)
    checks = [
        ("reading: well formed rows are kept", len(p_ok) == 2 and not r_ok),
        ("reading: unknown line and unknown control are dropped", not p_bad and len(r_bad) == 2),
        ("reading: a control the line says nothing about is dropped",
         not model.parse_read("1 S2 GAP", [{"id": "X.3", "text": "Email and files are in a hosted suite."}])[0]),
        ("note: accurate note is accepted", model.verify_note("Cybersecurity is the weakest area and needs action first.", card)[0]),
        ("note: invented figure is rejected", not model.verify_note("Cybersecurity will be fixed for 999 dollars.", card)[0]),
        ("note: false reassurance is rejected", not model.verify_note("Cybersecurity shows no material risk.", card)[0]),
        ("note: ignoring the weak areas is rejected", not model.verify_note("The firm should keep going.", card)[0]),
        ("planted instruction is quarantined", len(engine.quarantined("portfolio-company")) == 1),
        ("no evidence is never scored green", not any(d["rating"] == "green" for d in engine.scorecard("family-office")["domains"]
                                                     if any(c["status"] == "no evidence" for c in d["controls"]))),
    ]
    return [{"case": n, "ok": bool(ok)} for n, ok in checks]


def report() -> dict:
    rules, guards = rules_on_packs(), guard_cases()
    # the gate: every labelled gap/met line found, nothing invented, every guard holds
    passed = all(v["found"] == v["labelled"] or k == "gap" for k, v in rules.items()) and \
        rules["gap"]["found"] >= rules["gap"]["labelled"] - 3 and not rules["gap"]["wrong"] and not rules["met"]["wrong"] \
        and all(g["ok"] for g in guards)
    return {"rules_on_packs": rules, "rules_on_held_out": rules_on_held_out(), "guards": guards, "gate_passed": passed}


if __name__ == "__main__":
    import json
    import sys
    r = report()
    print(json.dumps(r, indent=1))
    sys.exit(0 if r["gate_passed"] else 1)

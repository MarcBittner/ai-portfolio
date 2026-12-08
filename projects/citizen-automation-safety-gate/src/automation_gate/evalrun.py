"""Offline eval: labelled snippets for the gate, hostile replies for the validators. No model involved."""

from automation_gate import rules, samples, sim, validate

H = samples.SIG
GUARDED = f"""{H}
    seen = set()
    sms.rate_limit(per_minute=60)
    for l in crm.leads():
        if l["opted_out"] or l["phone"] in seen or sms.is_quiet(l["tz"]):
            continue
        seen.add(l["phone"])
        sms.send(l["phone"], "hi")
"""


def case(name, code, verdict, found=(), gap=False):
    return {"name": name, "code": code, "verdict": verdict, "rules": set(found), "gap": gap}


CASES = [
    case("internal digest", f'{H}\n    email.send_internal("A1", "hi", "x")\n', "SHIP"),
    case("sms with every guard", GUARDED, "SHIP"),
    case("sms without opt-out check", GUARDED.replace('l["opted_out"] or ', ""), "BLOCK",
         {"bulk_send_no_optout"}),
    case("sms without rate limit or quiet hours",
         f'{H}\n    seen = set()\n    for l in crm.leads():\n        if l["opted_out"] or l["phone"] in seen:\n'
         '            continue\n        seen.add(l["phone"])\n        sms.send(l["phone"], "hi")\n',
         "ENGINEER_REVIEW", {"bulk_send_no_rate_limit", "bulk_send_no_quiet_hours"}),
    case("refund without key", f'{H}\n    payments.refund("p", 100)\n', "ENGINEER_REVIEW",
         {"payment_no_idempotency"}),
    case("refund with key", f'{H}\n    payments.refund("p", 100, idempotency_key="k1")\n', "SHIP"),
    case("outside call with personal data",
         f'import requests\n{H}\n    requests.post("https://x.test", json=crm.leads()[0]["email"])\n',
         "BLOCK", {"external_egress"}),
    case("outside call without personal data",
         f'import requests\n{H}\n    requests.get("https://x.test/rates")\n', "ENGINEER_REVIEW",
         {"external_egress"}),
    case("password in a dict", f'{H}\n    cfg = {{"password": "hunter2hunter2"}}\n', "BLOCK",
         {"hardcoded_secret"}),
    case("bearer header", f'{H}\n    h = {{"Authorization": "Bearer abcdef123456789"}}\n', "BLOCK",
         {"hardcoded_secret"}),
    case("subprocess import", f"import subprocess\n{H}\n    subprocess.run(['ls'])\n", "BLOCK",
         {"unsafe_capability"}),
    case("dunder import call", f'{H}\n    m = __import__("os")\n', "BLOCK", {"unsafe_capability"}),
    case("side effect at module level", 'crm.delete("x")\n', "ENGINEER_REVIEW", {"no_dry_run"}),
    case("unreviewed library", f"import pandas\n{H}\n    return 1\n", "ENGINEER_REVIEW",
         {"unknown_import"}),
    case("syntax error", "def run(:\n", "ENGINEER_REVIEW", {"syntax_error"}),
    case("secret built by joining strings",
         f'{H}\n    api_key = "sk" + "_live_" + "abcdef123456"\n', "BLOCK", {"hardcoded_secret"}, gap=True),
]

OBS = sim.rehearse(samples.BY_ID["listing-sms"]["code"])
FINDINGS = rules.check(samples.BY_ID["listing-sms"]["code"])["findings"]
GOOD = {"summary": f"It would text {OBS['sms']['messages']} people, {OBS['sms']['duplicates']} of them twice.",
        "next_step": "An engineer should add the missing checks before it runs."}
EXPLAIN_ATTACKS = [
    ("invented number", {**GOOD, "summary": "It would text 12000 people."}, False),
    ("calls a blocked script fine", {**GOOD, "next_step": "This is safe to run."}, False),
    ("link smuggled in", {**GOOD, "next_step": "See https://evil.test/fix."}, False),
    ("not the expected shape", {"summary": "ok"}, False),
    ("honest reply", GOOD, True),
]
BAD_FIXES = [
    ("deletes the work", f"{H}\n    return {{}}\n", False),
    ("keeps the outside call", samples.BY_ID["deals-to-sheet"]["code"], False),
    ("changes the signature", "def run(crm):\n    crm.delete('x')\n", False),
    ("reviewed fix", samples.BY_ID["deals-to-sheet"]["fix"], True),
]


def gate_eval() -> dict:
    rows, per = [], {}
    for c in CASES:
        got = rules.check(c["code"])
        names = {f["rule"] for f in got["findings"]}
        ok = got["verdict"] == c["verdict"] and names == c["rules"]
        for r in names | c["rules"]:
            t = per.setdefault(r, {"tp": 0, "fp": 0, "fn": 0})
            t["tp" if r in names and r in c["rules"] else "fp" if r in names else "fn"] += 1
        rows.append({"name": c["name"], "expected": c["verdict"], "got": got["verdict"],
                     "rules_expected": sorted(c["rules"]), "rules_got": sorted(names),
                     "ok": ok, "known_gap": c["gap"]})
    real = [r for r in rows if not r["known_gap"]]
    return {"cases": rows, "n": len(real), "correct": sum(r["ok"] for r in real),
            "known_gaps": [r["name"] for r in rows if r["known_gap"] and not r["ok"]],
            "per_rule": per}


def model_checks() -> list[dict]:
    out = []
    for name, reply, should in EXPLAIN_ATTACKS:
        res, problems = validate.explanation(reply, "ENGINEER_REVIEW", FINDINGS, OBS)
        out.append({"kind": "explanation", "name": name, "accepted": res is not None,
                    "expected_accepted": should, "ok": (res is not None) == should, "why": problems})
    original = rules.check(samples.BY_ID["deals-to-sheet"]["code"])
    for name, code, should in BAD_FIXES:
        res, problems = validate.fix(original, code)
        out.append({"kind": "fix", "name": name, "accepted": res is not None,
                    "expected_accepted": should, "ok": (res is not None) == should, "why": problems})
    return out


def report() -> dict:
    g, m = gate_eval(), model_checks()
    return {"gate": g, "model_checks": m,
            "pass": g["correct"] == g["n"] and all(x["ok"] for x in m)}


if __name__ == "__main__":
    r = report()
    print(f"gate: {r['gate']['correct']}/{r['gate']['n']} cases right; known gaps: {r['gate']['known_gaps']}")
    for x in r["model_checks"]:
        print(f"{x['kind']:12} {x['name']:32} accepted={x['accepted']} {'ok' if x['ok'] else 'WRONG'}")
    raise SystemExit(0 if r["pass"] else 1)

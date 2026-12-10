from . import engine

EXPECTED = {"vpn-managed": True, "mobile-managed": True, "mfa-passed": False, "hosting-only": False}
VERDICTS = {"s-7f3a": "stolen token", "s-b210": "stolen token", "s-1111": "benign network change", "s-2222": "benign network change",
            "s-3333": "benign network change", "s-4444": "benign network change"}


def run():
    rows = [{"class": "unit test", "case": f"{t['rule']}: {t['test']}", "expected": t["want"], "got": t["got"], "pass": t["pass"]} for t in engine.run_tests()]
    for change, want in EXPECTED.items():
        got = engine.gate(change)["merge"]
        rows.append({"class": "tuning gate", "case": engine.TUNINGS[change]["label"], "expected": "merge" if want else "block", "got": "merge" if got else "block",
                     "pass": got == want})
    for session, want in VERDICTS.items():
        got = engine.facts(session)["verdict"]
        rows.append({"class": "session verdict", "case": session, "expected": want, "got": got, "pass": got == want})
    summary = {}
    for r in rows:
        s = summary.setdefault(r["class"], {"n": 0, "pass": 0})
        s["n"] += 1
        s["pass"] += r["pass"]
    return {"rows": rows, "summary": summary}

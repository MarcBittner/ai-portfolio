"""Customer acceptance run: every user against every question, plus the failure cases. No model needed."""
from . import answer, audit, data, identity, mapping


def run(break_filter: bool = False) -> dict:
    classes: dict[str, list] = {k: [] for k in ("entitled gets the record", "not entitled sees nothing", "bad token refused",
                                                "stale permissions refused", "bad mapping blocked", "secrets never indexed")}
    docs = {d["id"]: d for d in answer.DOCS}
    for user, u in data.USERS.items():
        for case in data.QUESTIONS:
            doc = docs[case["doc"]]
            entitled = bool(set(u["groups"]) & set(doc["groups"]))
            found = answer.search(case["q"], answer.DOCS) if break_filter else answer.ask(identity.mint(user), case["q"], use_model=False)["records"]
            got = [d["id"] for d in found]
            if entitled:
                classes["entitled gets the record"].append((f"{user}: {case['doc']}", case["doc"] in got))
            else:
                ok = all(set(u["groups"]) & set(docs[i]["groups"]) for i in got)
                classes["not entitled sees nothing"].append((f"{user}: {case['doc']}", ok))
    q = data.QUESTIONS[1]["q"]
    bad = {"forged group": identity.forge(identity.mint("dev"), "compliance"), "expired": identity.mint("ana", ttl=-1), "garbage": "a.b.c"}
    for name, tok in bad.items():
        classes["bad token refused"].append((name, answer.ask(tok, q, use_model=False)["verdict"] == "token refused"))
    classes["stale permissions refused"].append(("snapshot 60 min old", answer.ask(identity.mint("ana"), q, acl_age_min=60, use_model=False)["verdict"] == "failed closed"))
    for name, src in data.SOURCES.items():
        recs = src["records"]
        wrong = {**mapping.heuristic(recs), "groups": {"wiki": "seen_by", "cases": "watchers", "share": "last_opened_by"}[name]}
        classes["bad mapping blocked"].append((name, not mapping.validate(recs, wrong)["ok"]))
    for d in answer.DOCS:
        classes["secrets never indexed"].append((d["id"], mapping.redact(d["title"] + d["body"])[1] == []))
    classes["secrets never indexed"].append(("audit log holds no record text", all(d["body"][:30] not in str(audit.entries()) for d in answer.DOCS)))
    table = [{"check": k, "passed": sum(ok for _, ok in v), "total": len(v), "failed": [n for n, ok in v if not ok]} for k, v in classes.items()]
    return {"table": table, "accepted": all(r["passed"] == r["total"] for r in table), "filter": "REMOVED (deliberately broken)" if break_filter else "on"}


if __name__ == "__main__":
    report = run()
    for r in report["table"]:
        print(f"{r['check']:<28} {r['passed']}/{r['total']}")
    print("ACCEPTED" if report["accepted"] else "REJECTED")
    raise SystemExit(0 if report["accepted"] else 1)

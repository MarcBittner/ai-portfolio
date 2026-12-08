"""Security test sheet: each probe is run live, as a named user, against a fresh
throwaway workspace, and compared with the outcome the policy says it must have."""

from __future__ import annotations

from board_gov import auth, data, minutes
from board_gov.store import Denied, Store


def _user(store: Store, name: str):
    return store.principal(data.uid("user", data.email(name)))


def _mid(key: str) -> str:
    return data.uid("meeting", key)


def _outcome(fn) -> str:
    try:
        fn()
        return "allowed"
    except Denied as exc:
        return exc.kind


def _analysis(store: Store, p) -> dict:
    meeting = store.repo(p).get_meeting(_mid("h-board"))
    return minutes.analyse(meeting["lines"], store.repo(p).members(), meeting["date"])


def run() -> dict:
    s = Store()
    maya, tom, priya, leo = (_user(s, n) for n in
                             ("Maya Chen", "Tom Okafor", "Priya Raman", "Leo Brandt"))
    ana, ben = _user(s, "Ana Souza"), _user(s, "Ben Hart")
    grace = _user(s, "Grace Liu")
    s.repo(maya).save_analysis(_mid("h-board"), _analysis(s, maya))
    items = s.repo(maya).get_meeting(_mid("h-board"))["items"]
    item = next(i for i in items if i["owner_label"] == "Tom Okafor")
    accepted = next(i for i in items if i["owner_label"] == "Priya Raman")
    s.repo(maya).decide_item(accepted["id"], "accept")

    rows: list[tuple[str, str, str, str]] = []

    def probe(group, text, expect, fn):
        rows.append((group, text, expect, _outcome(fn)))

    G = "Tenant isolation"
    probe(G, "Harbor chair reads a Harbor meeting by id", "allowed",
          lambda: s.repo(maya).get_meeting(_mid("h-board")))
    probe(G, "Harbor chair reads a Riverside meeting by guessed id", "not_found",
          lambda: s.repo(maya).get_meeting(_mid("r-board")))
    probe(G, "Riverside chair reads a Harbor meeting by guessed id", "not_found",
          lambda: s.repo(ana).get_meeting(_mid("h-board")))
    rows.append((G, "Harbor meeting list contains no Riverside rows", "0",
                 str(sum(1 for m in s.repo(maya).list_meetings()
                         if m["org_id"] != maya.org_id))))
    probe(G, "Riverside secretary accepts a Harbor action item", "not_found",
          lambda: s.repo(ben).decide_item(item["id"], "accept"))
    probe(G, "Harbor secretary creates a meeting stamped with Riverside's org id", "forbidden",
          lambda: s.repo(tom).create_meeting("x", "2026-12-01", [("a", "b")],
                                             org_id=ana.org_id))
    probe(G, "Harbor chair lists Riverside members", "not_found",
          lambda: s.repo(maya).members(ana.org_id))
    rows.append((G, "Riverside audit log holds no Harbor entries", "0",
                 str(sum(1 for e in s.repo(ana).audit_log()["entries"] if e["target"] in
                         {_mid(k) for k in ("h-board", "h-comp", "h-fin")}))))

    G = "Roles inside one organisation"
    probe(G, "Member runs the AI minutes generator", "forbidden",
          lambda: s.repo(priya).save_analysis(_mid("h-board"), _analysis(s, maya)))
    probe(G, "Observer accepts an AI-proposed item", "forbidden",
          lambda: s.repo(leo).decide_item(item["id"], "accept"))
    probe(G, "Secretary accepts an AI-proposed item", "allowed",
          lambda: s.repo(tom).decide_item(item["id"], "accept"))
    probe(G, "Member marks their own accepted item done", "allowed",
          lambda: s.repo(priya).mark_done(accepted["id"]))
    probe(G, "Member marks someone else's item done", "forbidden",
          lambda: s.repo(priya).mark_done(item["id"]))
    probe(G, "Secretary changes what is shared with the funder", "forbidden",
          lambda: s.repo(tom).set_shared(_mid("h-board"), False))
    probe(G, "Member reads the audit log", "forbidden", lambda: s.repo(priya).audit_log())

    G = "Funder access"
    probe(G, "Funder reads a meeting the chair shared", "allowed",
          lambda: s.repo(grace).get_meeting(_mid("h-board")))
    probe(G, "Funder reads a confidential meeting that was not shared", "not_found",
          lambda: s.repo(grace).get_meeting(_mid("h-comp")))
    probe(G, "Funder reads the other organisation's meeting", "not_found",
          lambda: s.repo(grace).get_meeting(_mid("r-board")))
    probe(G, "Funder accepts an item on a shared meeting", "forbidden",
          lambda: s.repo(grace).decide_item(item["id"], "accept"))
    s.repo(maya).set_shared(_mid("h-board"), False)
    probe(G, "After the chair unshares it, the funder loses access", "not_found",
          lambda: s.repo(grace).get_meeting(_mid("h-board")))

    G = "Login and audit"
    sess = auth.Sessions()
    pending = sess.start(maya.user_id)
    probe(G, "Password-only session (no MFA step) used as a login token", "not_found",
          lambda: _need(sess.resolve(pending)))
    probe(G, "Forged session token", "not_found", lambda: _need(sess.resolve("s_forged")))
    secret = auth.totp_secret_for(data.email("Maya Chen"))
    rows.append((G, "Correct TOTP code accepted", "True",
                 str(auth.verify_totp(secret, auth.totp(secret)))))
    rows.append((G, "Wrong TOTP code rejected", "False",
                 str(auth.verify_totp(secret, "000000", at=1_000_000))))
    for _ in range(auth.MAX_FAILURES):
        sess.fail("a@example.test")
    rows.append((G, "Account locks after repeated failed logins", "True",
                 str(sess.locked("a@example.test"))))
    org = maya.org_id
    chain = s.verify_chain(org)
    rows.append((G, "Audit chain verifies on the untouched log", "True", str(chain["ok"])))
    with s.lock:
        s.db.execute("UPDATE audit SET detail='edited' WHERE org_id=? AND seq=2", (org,))
    rows.append((G, "Audit chain detects an edited entry", "False",
                 str(s.verify_chain(org)["ok"])))

    probes = [{"group": g, "probe": t, "expected": e, "actual": a, "pass": e == a}
              for g, t, e, a in rows]
    return {"probes": probes, "passed": all(p["pass"] for p in probes),
            "total": len(probes)}


def _need(user_id: str | None) -> None:
    if user_id is None:
        from board_gov.store import not_found
        raise not_found()

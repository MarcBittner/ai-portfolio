"""Follow each request through the systems, name what broke, and say what may be repaired without asking."""

import sqlite3
from bisect import bisect_right
from collections import defaultdict

from .tables import Settings, Tables, load, money, usd

# Lower is handled first.
TIER = {"no_answer": 1, "wrong_client": 0, "client_disagrees": 0, "no_project": 1, "two_projects": 1, "wrong_language": 1,
        "two_deals": 1}
# More loose projects than MAX_LOOSE are not weighed by rule, a person looks. MAX_SHOWN of them become buttons.
MAX_LOOSE, MAX_SHOWN = 100, 20
TITLE = {
    "wrong_client": "Project sits in another client's account",
    "client_disagrees": "Form and CRM name different clients",
    "no_deal": "Request never reached the CRM",
    "two_deals": "Several CRM deals for one request",
    "no_project": "Paid, but no project",
    "no_answer": "Asked for a project, no answer",
    "two_projects": "Two projects for one deal",
    "wrong_language": "Project has the wrong language",
    "paid_twice": "Client paid too much",
    "not_paid": "Project runs without full payment",
    "no_invoice": "Project without invoice",
    "wrong_invoice": "Invoice does not match the price",
    "no_email": "Client got no confirmation",
    "bounced": "Confirmation bounced",
}


def rows(db: sqlite3.Connection, sql: str, *args) -> list[dict]:
    return [dict(r) for r in db.execute(sql, args)]


def request_rows(db: sqlite3.Connection) -> list[dict]:
    """One row per request, with its deal and the sum of the money that stayed paid."""
    return rows(db, """
        SELECT r.*, d.deal_id, d.account_id AS deal_account, d.created_at AS deal_at, d.amount AS price,
               COALESCE(a.name, r.account_id) AS client,
               (SELECT SUM(amount) FROM payments p WHERE p.deal_id = d.deal_id AND p.status = 'succeeded') AS paid,
               (SELECT MIN(paid_at) FROM payments p WHERE p.deal_id = d.deal_id AND p.status = 'succeeded') AS paid_at,
               (SELECT COUNT(*) FROM payments p WHERE p.deal_id = d.deal_id AND p.status = 'refunded') AS refunds,
               (SELECT COUNT(*) FROM deals x WHERE x.request_id = r.request_id) AS deals
        FROM requests r
        LEFT JOIN deals d ON d.deal_id = (SELECT MIN(deal_id) FROM deals WHERE request_id = r.request_id)
        LEFT JOIN accounts a ON a.account_id = r.account_id
        ORDER BY r.submitted_at, r.request_id
    """)


def account_name(db: sqlite3.Connection, account_id: str) -> str:
    row = db.execute("SELECT name FROM accounts WHERE account_id = ?", (account_id,)).fetchone()
    return row["name"] if row else account_id


def projects_of(db: sqlite3.Connection, deal_id: str) -> list[dict]:
    return rows(db, """
        SELECT p.*, (SELECT invoice_id FROM invoices i WHERE i.project_id = p.project_id) AS invoice_id
        FROM projects p WHERE external_ref = ? AND status != 'cancelled' ORDER BY created_at, project_id
    """, deal_id)


def candidates(db: sqlite3.Connection, r: dict, limit: int = -1, wanted: tuple | None = None) -> list[dict]:
    """Projects without a deal number that could belong to this request; with `wanted`, only in those languages."""
    languages = "AND source_lang = ? COLLATE NOCASE AND target_lang = ? COLLATE NOCASE" if wanted else ""
    return rows(db, f"""
        SELECT * FROM projects WHERE external_ref = '' AND status != 'cancelled'
           AND account_id = ? AND service = ? AND created_at >= ? {languages} ORDER BY created_at, project_id LIMIT ?
    """, r["account_id"], r["service"], r["submitted_at"], *(wanted or ()), limit)


def pair(p: dict) -> tuple[str, str]:
    return p["source_lang"].upper(), p["target_lang"].upper()


def wanted_pair(r: dict, s: Settings) -> tuple[str | None, str | None]:
    return s.to_system(r["source_lang"]), s.to_system(r["target_lang"])


def waiting_requests(db: sqlite3.Connection, s: Settings) -> dict[tuple, list[str]]:
    """When each paid request without a project was sent, by client, service and languages."""
    out = defaultdict(list)
    for o in rows(db, """
        SELECT o.* FROM requests o WHERE EXISTS (
          SELECT 1 FROM deals d WHERE d.request_id = o.request_id
            AND EXISTS (SELECT 1 FROM payments p WHERE p.deal_id = d.deal_id AND p.status = 'succeeded')
            AND NOT EXISTS (SELECT 1 FROM projects p WHERE p.external_ref = d.deal_id AND p.status != 'cancelled'))
        ORDER BY o.submitted_at
    """):
        out[o["account_id"], o["service"], wanted_pair(o, s)].append(o["submitted_at"])
    return out


def claimants(waiting: dict, r: dict, project: dict, wanted: tuple) -> int:
    """Other paid requests without a project that fit this hand-made one exactly."""
    has = pair(project)
    return bisect_right(waiting.get((r["account_id"], r["service"], has), ()), project["created_at"]) - (wanted == has)


def invoice_step(r: dict) -> dict:
    return {"op": "create_invoice", "deal_id": r["deal_id"], "label": f"Invoice ${usd(r['price'])}"}


def email_step(r: dict) -> dict:
    return {"op": "send_confirmation", "deal_id": r["deal_id"], "label": f"Send confirmation to {r['contact_email']}"}


def brk(kind: str, why: str, owner: str, steps=(), choices=()) -> dict:
    return {"kind": kind, "title": TITLE[kind], "why": why, "owner": owner, "steps": list(steps), "choices": list(choices)}


def no_project(db: sqlite3.Connection, r: dict, s: Settings, waiting: dict) -> dict:
    kind, ref = "no_project", r["deal_id"]
    source, target = wanted_pair(r, s)
    if r["paid"] < r["price"]:
        return brk(kind, f"Only ${usd(r['paid'])} of ${usd(r['price'])} is paid. Work should not start before "
                   "Finance agrees.", "Finance")
    # A project in another language may be this job typed wrongly, unless it fits another request exactly.
    fits = candidates(db, r, MAX_LOOSE + 1, (source, target))
    loose = fits + [p for p in candidates(db, r, MAX_LOOSE + 1) if pair(p) != (source, target)]
    found = [p for p in loose if pair(p) == (source, target) or not claimants(waiting, r, p, (source, target))]
    if len(loose) > MAX_LOOSE:
        found = loose
    late = r["needed_by"] <= s.as_of
    follow = [invoice_step(r), email_step(r)]
    if found:
        if len(found) == 1 and fits and not late and not claimants(waiting, r, found[0], (source, target)):
            p = found[0]
            return brk(kind, f"Someone already made {p['project_id']} by hand on {p['created_at']}: same client, service "
                       "and languages, but no deal number. Making another would send the job to two linguists.",
                       "Engineering",
                       [{"op": "link_project", "deal_id": ref, "project_id": p["project_id"],
                         "label": f"Write {ref} on {p['project_id']}"}, *follow])
        count, found = len(found), found[:MAX_SHOWN]
        shown_all = count == len(found)
        names = ", ".join(f"{p['project_id']} ({p['source_lang']} to {p['target_lang']})" for p in found)
        return brk(kind, f"Made by hand for this client, without a deal number: {names}"
                   + ("" if shown_all else f", and more, {f'over {MAX_LOOSE}' if count > MAX_LOOSE else count} in all")
                   + ". The records do not show which request it belongs to, so a person has to say."
                   + (f" The job was needed by {r['needed_by']}, which has passed." if late else ""), "Operations",
                   choices=[{"op": "link_project", "deal_id": ref, "project_id": p["project_id"],
                             "label": f"It is {p['project_id']}"} for p in found]
                   + [{"op": "mark_separate", "deal_id": ref, "label": "None of these"}] * shown_all)
    unmapped = [c for c, known in ((r["source_lang"], source), (r["target_lang"], target)) if not known]
    if unmapped:
        return brk(kind, f"The language map has no line for {' and '.join(unmapped)}. A guess could hire the wrong "
                   "linguist. Add the line under Data and rules.", "Operations")
    if late:
        return brk(kind, f"It was needed by {r['needed_by']}, which has passed. Call the client before anything is booked.",
                   "Sales", choices=[
                       {"op": "set_date", "deal_id": ref, "needs": "date", "label": "Client agreed a new date"},
                       {"op": "refund", "deal_id": ref, "payment_id": "", "label": f"Refund ${usd(r['paid'])}"}])
    return brk(kind, f"Paid {r['paid_at']}. The project system has nothing under {ref}, and nobody made it by hand.",
               "Engineering", [
                   {"op": "create_project", "deal_id": ref, "account_id": r["account_id"], "service": r["service"],
                    "source_lang": source, "target_lang": target,
                    "label": f"Create project {source} to {target}, reference {ref}"}, *follow])


def project_breaks(db: sqlite3.Connection, r: dict, projects: list[dict], s: Settings) -> list[dict]:
    out = []
    if len(projects) > 1:
        # The one that has the invoice stays; without invoices, the oldest.
        keep = next((p for p in projects if p["invoice_id"]), projects[0])
        others = [p for p in projects if p is not keep]
        out.append(brk("two_projects", f"{' and '.join(p['project_id'] for p in projects)} both carry {r['deal_id']}. "
                       f"{keep['project_id']} {'has the invoice' if keep['invoice_id'] else 'is the older one'}. "
                       "Ask which linguist has started before one is cancelled.", "Operations",
                       choices=[{"op": "cancel_project", "project_id": p["project_id"],
                                 "label": f"Cancel {p['project_id']}"} for p in [*others, keep]]))
    p = next((x for x in projects if x["invoice_id"]), projects[0])
    for x in projects:
        if x["account_id"] != r["account_id"]:
            out.append(brk("wrong_client", f"{x['project_id']} has belonged to {account_name(db, x['account_id'])} since "
                           f"{x['created_at']}. That client can open {r['client']}'s documents. The request and the CRM "
                           f"both say {r['client']}.", "Engineering",
                           [{"op": "move_project", "project_id": x["project_id"], "account_id": r["account_id"],
                             "label": f"Move {x['project_id']} to {r['client']}"}]))
    source, target = wanted_pair(r, s)
    if source and target and pair(p) != (source, target):
        out.append(brk("wrong_language", f"The client asked for {r['source_lang']} to {r['target_lang']} ({source} to "
                       f"{target}). {p['project_id']} says {p['source_lang']} to {p['target_lang']}. A linguist may have "
                       "started.", "Operations",
                       choices=[{"op": "set_language", "project_id": p["project_id"], "source_lang": source,
                                 "target_lang": target, "label": f"Set {p['project_id']} to {source} to {target}"}]))
    # Only the sync adds invoice and mail by itself, so only its projects get time to do so.
    by_sync = p["created_by"] == "sync"
    if (r["paid"] or 0) < r["price"]:
        got = f"Only ${usd(r['paid'])} of ${usd(r['price'])} is paid." if r["paid"] else (
            "The payment was refunded." if r["refunds"] else f"Nothing of ${usd(r['price'])} is paid.")
        out.append(brk("not_paid", f"{p['project_id']} is {p['status']}. {got}", "Finance"))
    elif not p["invoice_id"] and (not by_sync or p["created_at"] <= s.before(s.invoice_minutes)):
        out.append(brk("no_invoice", f"{p['project_id']} was created {p['created_at']} and has no invoice.",
                       "Engineering", [invoice_step(r)]))
    if p["invoice_id"]:
        inv = rows(db, "SELECT * FROM invoices WHERE invoice_id = ?", p["invoice_id"])[0]
        if inv["amount"] != r["price"]:
            out.append(brk("wrong_invoice", f"{inv['invoice_id']} says ${usd(inv['amount'])}. The agreed price is "
                           f"${usd(r['price'])}.", "Finance",
                           choices=[{"op": "set_invoice", "invoice_id": inv["invoice_id"], "amount": money(r["price"]),
                                     "label": f"Set {inv['invoice_id']} to ${usd(r['price'])}"}]))
    mails = rows(db, "SELECT * FROM emails WHERE deal_id = ? ORDER BY sent_at, email_id", r["deal_id"])
    if not mails:
        if not by_sync or p["created_at"] <= s.before(s.email_minutes):
            out.append(brk("no_email", f"{p['project_id']} exists since {p['created_at']}, but no confirmation was sent.",
                           "Engineering", [email_step(r)]))
    elif all(m["status"] == "bounced" for m in mails):
        out.append(brk("bounced", f"The mail to {mails[-1]['to_email']} came back. The client does not know the job is "
                       "booked.", "Sales",
                       choices=[{"op": "told_by_phone", "deal_id": r["deal_id"], "label": "Client told by phone"}]))
    return out


def request_breaks(db: sqlite3.Connection, r: dict, s: Settings, waiting: dict, unanswered=frozenset()) -> list[dict]:
    if r["deal_id"] in unanswered:
        return [brk("no_answer", f"The project system was asked for a project for {r['deal_id']} and went silent. Nobody "
                    "knows yet whether it was made. Look it up before anything is sent again.", "Engineering")]
    if not r["deal_id"]:
        if r["submitted_at"] > s.before(s.deal_minutes):
            return []
        return [brk("no_deal", f"Sent {r['submitted_at']}. The CRM has no deal for it, so nobody in Sales has seen it.",
                    "Engineering", [{"op": "create_deal", "request_id": r["request_id"],
                                     "label": f"Create the deal for {r['client']}, ${usd(r['quote'])}"}])]
    if r["deals"] > 1:
        each = rows(db, """
            SELECT d.deal_id, (SELECT SUM(amount) FROM payments p WHERE p.deal_id = d.deal_id AND p.status = 'succeeded') AS paid
            FROM deals d WHERE d.request_id = ? ORDER BY d.deal_id LIMIT 5""", r["request_id"])
        return [brk("two_deals", f"The CRM has {r['deals']} deals for {r['request_id']}. Paid: "
                    + ", ".join(f"${usd(d['paid'] or 0)} on {d['deal_id']}" for d in each)
                    + ". Merge them in the CRM and load the new export. Until then nothing is made or moved.", "Sales")]
    projects = projects_of(db, r["deal_id"])
    if r["deal_account"] != r["account_id"]:
        return [brk("client_disagrees", f"The form was sent from {r['client']}'s login, the CRM deal belongs to "
                    f"{account_name(db, r['deal_account'])}. Until someone knows which is right, nothing is moved or "
                    "created.", "Sales",
                    choices=[{"op": "set_deal_client", "deal_id": r["deal_id"], "account_id": r["account_id"],
                              "label": f"It is {r['client']}"}])]
    out = []
    if projects:
        out += project_breaks(db, r, projects, s)
    elif r["paid"] and r["paid_at"] <= s.before(s.project_minutes):
        out.append(no_project(db, r, s, waiting))
    extra = (r["paid"] or 0) - r["price"]
    if extra > 0:
        pays = rows(db, "SELECT * FROM payments WHERE deal_id = ? AND status = 'succeeded' "
                    "ORDER BY paid_at DESC, payment_id DESC", r["deal_id"])
        back = [p for p in pays if p["amount"] <= extra][:1]
        out.append(brk("paid_twice", f"{len(pays)} {'payment adds' if len(pays) == 1 else 'payments add'} up to ${usd(r['paid'])} for a price of "
                       f"${usd(r['price'])}.", "Finance",
                       choices=[{"op": "refund", "deal_id": r["deal_id"], "payment_id": p["payment_id"],
                                 "label": f"Refund {p['payment_id']}, ${usd(p['amount'])}"} for p in back]))
    return out


def trail(db: sqlite3.Connection, r: dict, breaks: list[dict]) -> list[dict]:
    """The six stations of one request, for the reader who wants to see the records behind a break."""
    kinds = {b["kind"] for b in breaks}

    def station(name, found, bad, text, nothing):
        state = "bad" if bad else "ok" if found else "none"
        return {"system": name, "state": state, "lines": text if found else [nothing]}

    deal = r["deal_id"]
    projects = projects_of(db, deal) if deal else []
    pays = rows(db, "SELECT * FROM payments WHERE deal_id = ? ORDER BY paid_at", deal) if deal else []
    invoices = [i for p in projects for i in rows(db, "SELECT * FROM invoices WHERE project_id = ?", p["project_id"])]
    mails = rows(db, "SELECT * FROM emails WHERE deal_id = ? ORDER BY sent_at", deal) if deal else []
    loose = candidates(db, r, MAX_SHOWN) if deal and not projects else []
    return [
        station("Web form", True, False, [r["request_id"], r["submitted_at"], f"{r['form']} form {r['form_version']}",
                                          f"{r['source_lang']} to {r['target_lang']}"], ""),
        station("CRM deal", deal, kinds & {"no_deal", "client_disagrees", "two_deals"},
                [deal, r["deal_at"], f"${usd(r['price'] or 0)}"], "No deal"),
        station("Payment", pays, kinds & {"paid_twice", "not_paid"},
                [f"{p['payment_id']} {p['status']} ${usd(p['amount'])}, {p['paid_at']}" for p in pays], "Not paid yet"),
        station("Project", projects, kinds & {"no_project", "no_answer", "two_projects", "wrong_client", "wrong_language"},
                [f"{p['project_id']}, {p['source_lang']} to {p['target_lang']}, {account_name(db, p['account_id'])}, "
                 f"{p['created_at']}, made by {p['created_by']}" for p in projects],
                "None with this deal number" + (f". By hand: {', '.join(p['project_id'] for p in loose)}" if loose else "")),
        station("Invoice", invoices, kinds & {"no_invoice", "wrong_invoice"},
                [f"{i['invoice_id']} ${usd(i['amount'])}" for i in invoices], "No invoice"),
        station("Confirmation", mails, kinds & {"no_email", "bounced"},
                [f"{m['status']}, {m['to_email']}, {m['sent_at']}" for m in mails], "Not sent"),
    ]


def build_report(db: sqlite3.Connection, s: Settings, unanswered=frozenset()) -> dict:
    items, waiting = [], 0
    all_requests, lost_requests = request_rows(db), waiting_requests(db, s)
    for r in all_requests:
        breaks = request_breaks(db, r, s, lost_requests, unanswered)
        if not breaks:
            waiting += bool(r["deal_id"] and not r["paid"] and not r["refunds"])
            continue
        tier = min(TIER.get(b["kind"], 2) for b in breaks)
        items.append({
            "request_id": r["request_id"], "deal_id": r["deal_id"], "client": r["client"], "service": r["service"],
            "pair": f"{r['source_lang']} to {r['target_lang']}", "needed_by": r["needed_by"],
            "date_passed": r["needed_by"] <= s.as_of, "paid": money(r["paid"] or 0), "tier": tier,
            "breaks": breaks, "trail": trail(db, r, breaks), "safe": any(b["steps"] for b in breaks),
        })
    items.sort(key=lambda i: (i["tier"], i["needed_by"], i["request_id"]))
    lost = [i for i in items if any(b["kind"] in ("no_project", "no_answer") for b in i["breaks"])]
    unplaced = rows(db, """
        SELECT p.payment_id, p.deal_id, p.amount, p.paid_at, d.request_id FROM payments p
        LEFT JOIN deals d ON d.deal_id = p.deal_id LEFT JOIN requests r ON r.request_id = d.request_id
        WHERE p.status = 'succeeded' AND r.request_id IS NULL ORDER BY p.paid_at, p.payment_id""")
    for p in unplaced:
        request_id = p.pop("request_id")
        p["why"] = f"its deal {p['deal_id']} " + (
            f"names request {request_id}, which is not in the form export" if request_id else "is not in the CRM export")
    deal_paid = {r["deal_id"]: r["paid"] for r in all_requests if r["deal_id"]}
    return {
        "items": items,
        "unplaced_payments": [p | {"amount": money(p["amount"])} for p in unplaced],
        "summary": {
            "requests": len(all_requests), "broken": len(items), "waiting_for_payment": waiting,
            "healthy": len(all_requests) - len(items) - waiting,
            "paid_no_project": len(lost), "money_no_project": money(sum(deal_paid[i["deal_id"]] for i in lost)),
            "safe": sum(i["safe"] for i in items), "for_people": sum(any(not b["steps"] for b in i["breaks"]) for i in items),
        },
    }


def report(tables: Tables, s: Settings, unanswered=frozenset()) -> dict:
    """What a call without an answer did is not known yet, so its project must not show up here."""
    db = load(tables)
    db.executemany("DELETE FROM projects WHERE external_ref = ?", [(ref,) for ref in unanswered])
    return build_report(db, s, unanswered)

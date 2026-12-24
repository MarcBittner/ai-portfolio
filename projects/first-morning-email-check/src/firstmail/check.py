"""Finds what the exports leave open, and works out for each seller whether an open point could change the email."""
import itertools
import json
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

from . import files, values
from .files import FileError

SCHEMA = (Path(__file__).parent / "schema.sql").read_text()
KNOWN_STAGES = {
    "prospect": "open", "qualified": "open", "avails sent": "open", "proposal": "open", "proposal sent": "open",
    "negotiation": "open", "io signed": "won", "closed won": "won", "won": "won", "closedwon": "won",
    "lost": "lost", "closed lost": "lost", "closedlost": "lost",
}
# The customer's report shows whether a stage is open, but not whether it is won or lost. These words break that tie.
CLOSED_WORDS = {
    "traffic": ("won", "traffic is the step after the order is signed"), "signed": ("won", "it is signed"),
    "booked": ("won", "it is booked"), "live": ("won", "the spots are on air"), "invoiced": ("won", "an invoice follows a sale"),
    "hold": ("lost", "nobody works on a deal that is on hold"), "paused": ("lost", "nobody works on a paused deal"),
    "dead": ("lost", "the name says so"), "declined": ("lost", "the name says so"),
}
MAX_LINES = 5
MAX_POINTS = 40
MAX_COMBINATIONS = 162
RECENT_DAYS = 45
DATE_LABEL = {"mdy": "Month first: 03/09 is March 9", "dmy": "Day first: 03/09 is 3 September"}
AMOUNT_LABEL = {"point": "1.250 is one and a quarter", "comma": "1.250 is one thousand two hundred fifty"}
STAGE_LABEL = {"open": "Still open", "won": "Won", "lost": "Lost or parked"}

Data = dict[str, list[dict[str, str]]]
Answers = dict[str, str]


def load(texts: dict[str, str]) -> Data:
    """Parses all files and checks that the ids in one exist in the others, where nothing else can explain a gap."""
    if missing := files.FILES.keys() - texts.keys():
        raise FileError(f"These files are missing: {', '.join(sorted(missing))}.")
    data = {kind: files.read(kind, texts[kind]) for kind in files.FILES}
    users = {u["user_id"] for u in data["users"]}
    for kind in ("accounts", "deals", "report"):
        for row in data[kind]:
            if row["owner_id"] not in users:
                raise FileError(f"{kind}, line {row['line']}: owner {row['owner_id']} is not in the users file.")
    markets = Counter(u["market"] for u in data["users"])
    if "" in markets:
        raise FileError("users: each user needs a market, because date and number styles are settled by market.")
    for row in data["report"]:
        if not re.fullmatch("[0-9]{1,9}", row["open_deals"]) or values.read_amount(row["open_amount"], "point") is None:
            raise FileError(f"report, line {row['line']}: open_deals and open_amount must be plain numbers such as 3 and 34100.50.")
    for row in data["messages"]:
        if values.read_date(row["date"], "mdy") is None or not row["date"][:4].isdigit():
            raise FileError(f"messages, line {row['line']}: the date must be written year first, such as 2027-03-09.")
        row["date"] = row["date"][:10]
    return data


class Desk:
    """The exports in an in-memory SQLite database, with one set of answers at a time."""

    def __init__(self, data: Data, today: date, answers: Answers | None = None):
        if not 2000 <= today.year <= 2100:
            raise FileError("The morning must be a date between the years 2000 and 2100.")
        self.data, self.today = data, today
        self.chosen = answers or {}
        self.db = db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        db.executescript(SCHEMA)
        for u in data["users"]:
            db.execute("INSERT INTO users VALUES (?,?,?,?,?)", (
                u["user_id"], u["name"], u["email"].lower(), u["active"].lower() in ("yes", "true", "1", "active"), u["market"]))
        for a in data["accounts"]:
            market = a["market"] or self.user(a["owner_id"])["market"]
            db.execute("INSERT INTO accounts VALUES (?,?,?,?,?,?)", (
                a["account_id"], a["name"], a["website"], market, a["owner_id"], values.site(a["website"])))
        db.executemany("INSERT INTO mailboxes VALUES (:address,:name,:aliases)",
                       [m | {"address": m["address"].lower(), "aliases": m["aliases"].lower()} for m in data["mailboxes"]])
        db.executemany("INSERT INTO contacts VALUES (:contact_id,:account_id,:name,:email)",
                       [c | {"email": c["email"].lower()} for c in data["contacts"]])
        db.executemany("INSERT INTO deals VALUES (:deal_id,:account_id,:name,:amount,:stage,:close_date,:created_date,"
                       ":owner_id,:next_step,:amount_point,:amount_comma,:close_mdy,:close_dmy)", [
                           d | {f"amount_{s}": values.read_amount(d["amount"], s) for s in ("point", "comma")}
                           | {f"close_{s}": values.read_date(d["close_date"], s) for s in ("mdy", "dmy")} for d in data["deals"]])
        db.executemany("INSERT INTO messages VALUES (lower(:mailbox),lower(:contact_email),:date)", data["messages"])
        db.executemany("INSERT INTO report VALUES (?,?,?)", [
            (r["owner_id"], int(r["open_deals"]), values.read_amount(r["open_amount"], "point")) for r in data["report"]])
        db.execute("INSERT INTO contacted SELECT c.account_id, max(m.date) FROM contacts c JOIN messages m "
                   "ON m.contact_email = c.email GROUP BY 1")
        db.execute("INSERT INTO today VALUES (?)", (today.isoformat(),))
        self.mail = {r["address"]: r["name"] for r in self.rows("SELECT address, name FROM mailboxes")}
        self.settled: list[dict] = []
        self.fixed: Answers = {}
        self.points: list[dict] = []
        self.pairs: dict[str, tuple[str, str]] = {}
        self._find()
        self._seen: dict[str, dict] = {}

    def rows(self, sql: str, *args) -> list[sqlite3.Row]:
        return self.db.execute(sql, args).fetchall()

    def user(self, user_id: str) -> dict[str, str]:
        return next(u for u in self.data["users"] if u["user_id"] == user_id)

    # ---- What the exports leave open

    def _point(self, id_: str, title: str, why: str, options: list[tuple[str, str]], default: str, evidence: list[str],
               suggestion: str | None = None, reason: str = "") -> None:
        self.points.append({"id": id_, "title": title, "why": why, "default": default, "evidence": evidence,
                            "options": [{"value": v, "label": t, "likely": True} for v, t in options], "suggestion": suggestion, "reason": reason})

    def _settle(self, id_: str, value: str, text: str) -> None:
        self.settled.append({"id": id_, "text": text})
        self.fixed[id_] = value

    def _find(self) -> None:
        self._styles()
        self._stages()
        self._mailboxes()
        self._leavers()
        self._twins()
        self._gaps()
        if len(self.points) > MAX_POINTS:
            raise FileError(f"{len(self.points)} open points are more than this demo takes at once. Clean the files first.")

    def _styles(self) -> None:
        market = {r[0]: r[1] for r in self.rows(
            "SELECT d.deal_id, coalesce(a.market, u.market) FROM deals d JOIN users u ON u.user_id = d.owner_id "
            "LEFT JOIN accounts a USING (account_id)")}
        by_market = defaultdict(list)
        for d in self.data["deals"]:
            by_market[market[d["deal_id"]]].append(d)
        for m, deals in sorted(by_market.items()):
            texts = [t for d in deals for t in (d["close_date"], d["created_date"]) if t]
            reads = {s: {t for t in texts if values.read_date(t, s)} for s in ("mdy", "dmy")}
            only = {"mdy": reads["mdy"] - reads["dmy"], "dmy": reads["dmy"] - reads["mdy"]}
            unclear = [t for t in texts if values.read_date(t, "mdy") != values.read_date(t, "dmy")]
            if unclear and bool(only["mdy"]) != bool(only["dmy"]):
                style = "mdy" if only["mdy"] else "dmy"
                self._settle(f"date:{m}", style, f"{m} writes the {'month' if style == 'mdy' else 'day'} first. "
                             f"{min(only[style])} can only be read that way.")
            elif unclear:
                future = {s: sum((values.read_date(d["created_date"], s) or "") > self.today.isoformat() for d in deals) for s in reads}
                good = next((s for s, o in (("mdy", "dmy"), ("dmy", "mdy")) if not future[s] and future[o] and not only["mdy"]), None)
                self._point(f"date:{m}", f"Does {m} write the day or the month first?",
                            "The rows contradict each other." if only["mdy"] else "Each date from this market is valid both ways.",
                            list(DATE_LABEL.items()), "mdy",
                            [f"Month first puts the creation of {future['mdy']} of {len(deals)} deals in the future.",
                             f"Day first puts {future['dmy']} there."],
                            good, "Then no deal is created in the future." if good else "")
            texts = [d["amount"] for d in deals if d["amount"]]
            only = {s: [t for t in texts if values.read_amount(t, s) is not None and values.read_amount(t, o) is None]
                    for s, o in (("point", "comma"), ("comma", "point"))}
            unclear = [t for t in texts if None not in (p := (values.read_amount(t, "point"), values.read_amount(t, "comma"))) and p[0] != p[1]]
            if (unclear or only["comma"]) and bool(only["point"]) != bool(only["comma"]):
                style = "point" if only["point"] else "comma"
                self._settle(f"amount:{m}", style, f"{m} writes amounts like {only[style][0]}, which can only be read one way.")
            elif unclear or only["comma"]:
                self._point(f"amount:{m}", f"Is {(unclear or texts)[0]} in {m} a small or a large amount?",
                            f"{len(unclear)} of {len(texts)} amounts from this market can be read both ways.",
                            list(AMOUNT_LABEL.items()), "point", [f"Amounts in the file: {', '.join(texts[:6])}."])

    def _stages(self) -> None:
        used = Counter(d["stage"] for d in self.data["deals"])
        for stage, n in used.items():
            if known := KNOWN_STAGES.get(stage.lower()):
                self.fixed[f"stage:{stage}"] = known
            else:
                self._point(f"stage:{stage}", f'What does the stage "{stage}" mean?',
                            f"{n} deal{'s are' if n > 1 else ' is'} in this stage and it is not a standard one.",
                            list(STAGE_LABEL.items()), "open",
                            [f"{d['name']} ({d['deal_id']}), {d['amount']}" for d in self.data["deals"] if d["stage"] == stage][:5])

    def _mailboxes(self) -> None:
        aliases = {a.strip(): r["address"] for r in self.rows("SELECT address, aliases FROM mailboxes")
                   for a in r["aliases"].replace(";", ",").split(",") if a.strip()}
        wrote = Counter()
        for r in self.rows("SELECT a.owner_id, m.mailbox, count(*) AS n FROM messages m JOIN contacts c ON c.email = m.contact_email "
                           "JOIN accounts a USING (account_id) GROUP BY 1, 2"):
            wrote[r["owner_id"], r["mailbox"]] = r["n"]
        own = {u["email"].lower() for u in self.data["users"]}
        for u in self.data["users"]:
            if u["active"].lower() not in ("yes", "true", "1", "active"):
                continue
            mail = u["email"].lower()
            if mail in self.mail:
                self.fixed[f"mailbox:{u['user_id']}"] = mail
            elif mail in aliases:
                self._settle(f"mailbox:{u['user_id']}", aliases[mail], f"{mail} is a second address of the mailbox {aliases[mail]}.")
            else:
                last = u["name"].split()[-1].lower()
                near = sorted(self.mail, key=lambda a: (-wrote[u["user_id"], a], last not in self.mail[a].lower(), a))
                rest = near
                near = [a for a in near if wrote[u["user_id"], a] or last in self.mail[a].lower()][:4]
                best = [a for a in near if wrote[u["user_id"], a] and a not in own]
                lead = best and all(wrote[u["user_id"], best[0]] > wrote[u["user_id"], a] for a in near if a != best[0])
                self._point(f"mailbox:{u['user_id']}", f"Which mailbox belongs to {u['name']}?",
                            f"The CRM has {u['email'] or 'no address'}, and no mailbox has that address. "
                            "The email shows a seller's deals, so the wrong mailbox shows them to somebody else.",
                            [(a, a) for a in near] + [("none", "No mailbox, send nothing")]
                            + [(a, a) for a in rest if a not in near][:200], "none",
                            [f"{a} wrote {wrote[u['user_id'], a]} messages to {u['name']}'s accounts." for a in near],
                            best[0] if lead else None, "It is the one that writes to these accounts." if lead else "")
                for o in self.points[-1]["options"]:
                    o["likely"] = o["value"] in [*near, "none"]

    def _leavers(self) -> None:
        active = [u for u in self.data["users"] if u["active"].lower() in ("yes", "true", "1", "active")]
        since = (self.today - timedelta(days=RECENT_DAYS)).isoformat()
        self.writer: dict[tuple[str, str], str] = {}
        mine_is = {u["user_id"]: self.fixed.get(id_ := f"mailbox:{u['user_id']}") or self.chosen.get(id_) for u in active}
        by_mail = {box: user for user, box in mine_is.items() if box}
        # Mailboxes that may still turn out to belong to a seller. Passing one over would name the wrong person.
        asked = {o["value"] for p in self.points if p["id"].startswith("mailbox:") and p["id"] not in self.chosen
                 for o in p["options"] if o["likely"]} - by_mail.keys()
        for u in self.data["users"]:
            mine = [d for d in self.data["deals"] if d["owner_id"] == u["user_id"]]
            if u in active or not mine:
                continue
            evidence = []
            for account in dict.fromkeys(d["account_id"] for d in mine):
                got = self.rows("SELECT m.mailbox, count(*) AS n, max(m.date) AS last, a.name FROM messages m JOIN contacts c "
                                "ON c.email = m.contact_email JOIN accounts a USING (account_id) WHERE account_id = ? AND m.date >= ? "
                                "GROUP BY m.mailbox ORDER BY last DESC, n DESC", account, since)
                last = next((r for r in got if r["mailbox"] in by_mail or r["mailbox"] in asked), None)
                if last and last["mailbox"] in by_mail:
                    heir = by_mail[last["mailbox"]]
                    self.writer[u["user_id"], account] = heir
                    evidence.append(f"{last['name']}: {self.user(heir)['name']} wrote last, on {last['last']}.")
                elif last:
                    evidence.append(f"{last['name']}: {last['mailbox']} wrote last, on {last['last']}. "
                                    "Whose mailbox that is, is still a question.")
                else:
                    evidence.append(f"{account}: no seller wrote in the last {RECENT_DAYS} days.")
            complete = all((u["user_id"], d["account_id"]) in self.writer for d in mine)
            self._point(f"owner:{u['user_id']}", f"Who takes over the deals of {u['name']}, who has left?",
                        f"{len(mine)} deal{'s belong' if len(mine) > 1 else ' belongs'} to a user who is not active. Nobody would hear about them.",
                        [("by_mail", "For each account, whoever writes to it now")] + [(a["user_id"], f"All to {a['name']}") for a in active]
                        + [("none", "Leave them out for now")], "none", evidence[:6],
                        "by_mail" if complete else None, "Every account already has somebody who writes to it." if complete else "")
            heirs = {h for (left, _), h in self.writer.items() if left == u["user_id"]}
            for o in self.points[-1]["options"]:
                o["likely"] = o["value"] in heirs | {"by_mail", "none"} or not heirs

    def _twins(self) -> None:
        groups = defaultdict(list)
        for r in self.rows("SELECT * FROM accounts WHERE site IS NOT NULL ORDER BY account_id"):
            groups[r["site"]].append(r)
        for site, rows in sorted(groups.items()):
            markets = defaultdict(list)
            for r in rows:
                markets[r["market"]].append(r)
            if len(markets) > 1:
                self.settled.append({"id": f"apart:{site}", "text": f"{rows[0]['name']} stays a separate account in "
                                     f"{' and '.join(sorted(markets))}. Each market sells to it on its own."})
            for same in markets.values():
                first = same[0]
                for other in same[1:]:
                    self.pairs[f"same:{first['account_id']}+{other['account_id']}"] = (other["account_id"], first["account_id"])
                    self._point(f"same:{first['account_id']}+{other['account_id']}",
                                f"Are {first['name']} and {other['name']} the same account?",
                                f"Both are in {first['market']} and both have the website {site}. "
                                "If they are one, a message to either counts as contact.",
                                [("merge", "Same account, read them as one"), ("keep", "Two accounts, keep both")], "keep",
                                [f"{r['account_id']} {r['name']}, last contact {self._last(r['account_id'])}." for r in (first, other)],
                                "merge", "Same website in the same market.")

    def _last(self, account: str) -> str:
        return self.rows("SELECT max(m.date) AS d FROM messages m JOIN contacts c ON c.email = m.contact_email WHERE account_id = ?",
                         account)[0]["d"] or "never"

    def _gaps(self) -> None:
        lost = self.rows("SELECT d.* FROM deals d LEFT JOIN accounts a USING (account_id) WHERE a.account_id IS NULL")
        if lost:
            n = len({r["account_id"] for r in lost})
            self._point("missing:accounts", f"{n} account{'s are' if n > 1 else ' is'} missing from the accounts export. What now?",
                        f"{len(lost)} deal{'s point' if len(lost) > 1 else ' points'} to an account that the file does not have. "
                        "Best is a new, complete export. Until then the seller can be told.",
                        [("leave_out", "Go on, and tell the seller"), ("wait", "Wait for a complete export")], "wait",
                        [f"{r['name']} ({r['deal_id']}) points to {r['account_id']}." for r in lost][:6],
                        "leave_out", "The email then says which deals it does not cover.")

    # ---- One set of answers

    def outcome(self, answers: Answers) -> dict:
        """Emails and totals under these answers. An open point counts with what a plain import would do."""
        full = {p["id"]: p["default"] for p in self.points} | self.fixed | answers
        # A mailbox decides who gets an email, not what it says, so the database is asked once for all of them.
        mail = {id_.partition(":")[2]: v for id_, v in full.items() if id_.startswith("mailbox:") and v != "none"}
        rest = {id_: v for id_, v in full.items() if not id_.startswith("mailbox:")}
        key = json.dumps(rest, sort_keys=True)
        if key not in self._seen:
            self._seen[key] = self._outcome(rest)
        return self._seen[key] | {"mail": mail}

    def _outcome(self, a: Answers) -> dict:
        db = self.db
        for t in ("date_style", "amount_style", "stage_meaning", "successor", "same_account"):
            db.execute(f"DELETE FROM {t}")
        for id_, v in a.items():
            kind, _, name = id_.partition(":")
            if kind == "date":
                db.execute("INSERT INTO date_style VALUES (?,?)", (name, v))
            elif kind == "amount":
                db.execute("INSERT INTO amount_style VALUES (?,?)", (name, v))
            elif kind == "stage":
                db.execute("INSERT INTO stage_meaning VALUES (?,?)", (name, v))
            elif kind == "same" and v == "merge":
                db.execute("INSERT INTO same_account VALUES (?,?)", self.pairs[id_])
            elif kind == "owner" and v != "none":
                for d in {d["account_id"] for d in self.data["deals"] if d["owner_id"] == name}:
                    to = self.writer.get((name, d)) if v == "by_mail" else v
                    if to:
                        db.execute("INSERT INTO successor VALUES (?,?,?)", (name, d, to))
        lines, notes = defaultdict(list), defaultdict(list)
        for r in self.rows("SELECT * FROM email_line WHERE reason IS NOT NULL ORDER BY rank, amount DESC, deal_id"):
            lines[r["seller_id"]].append(r)
        gap = defaultdict(list)
        for r in self.rows("SELECT seller_id, name FROM deal WHERE main_id IS NULL AND meaning = 'open' AND seller_id IS NOT NULL"):
            gap[r["seller_id"]].append(r["name"])
        for seller, names in gap.items():
            one = len(names) == 1
            notes[seller].append(f"{len(names)} open deal{' is' if one else 's are'} not covered here, because "
                                 f"{'its account is' if one else 'their accounts are'} missing from the export: {', '.join(names)}."
                                 if a["missing:accounts"] == "leave_out" else "")
        for r in self.rows("SELECT seller_id, group_concat(name || ' (' || close_text || ')', ', ') AS names FROM deal WHERE meaning = 'open' "
                           "AND close_date IS NULL AND close_text <> '' AND seller_id IS NOT NULL GROUP BY 1"):
            notes[r["seller_id"]].append(f"No close date could be read for: {r['names']}.")
        for seller, more in lines.items():
            if len(more) > MAX_LINES:
                notes[seller].append(f"And {len(more) - MAX_LINES} more that are less pressing.")
        totals = [{"owner_id": r["owner_id"], "name": r["name"], "deals": r["deals"], "amount": round(r["amount"], 2),
                   "unreadable": r["unreadable"], "report_deals": r["open_deals"], "report_amount": r["open_amount"],
                   "ok": r["open_amount"] is not None and r["deals"] == r["open_deals"]
                   and abs(r["amount"] - r["open_amount"]) < 0.005 and not r["unreadable"]}
                  for r in self.rows("SELECT t.*, r.open_deals, r.open_amount FROM owner_total t LEFT JOIN report r USING (owner_id) "
                                     "WHERE r.owner_id IS NOT NULL OR t.deals > 0 ORDER BY t.owner_id")]
        feeds = defaultdict(set)
        for r in self.rows("SELECT DISTINCT seller_id, owner_id FROM deal WHERE seller_id IS NOT NULL"):
            feeds[r["seller_id"]].add(r["owner_id"])
        return {"lines": {k: [{"deal": r["deal_id"], "text": self._say(r)} for r in v[:MAX_LINES]] for k, v in lines.items()}, "notes": {k: [x for x in v if x] for k, v in notes.items()},
                "gap": set(gap), "totals": totals, "feeds": feeds}

    def _say(self, r: sqlite3.Row) -> str:
        money = f"${r['amount']:,.2f}".removesuffix(".00") if r["amount"] is not None else "amount not readable"
        head = f"{r['name']}, {r['account']}, {money}: "
        if r["reason"] == "quiet":
            if not r["last_contact"]:
                return head + "no message to this account is on record."
            return head + f"no contact for {(self.today - date.fromisoformat(r['last_contact'])).days} days."
        days = (date.fromisoformat(r["close_date"]) - self.today).days
        if days < 0:
            return head + f"the close date passed {-days} day{'s' if days < -1 else ''} ago."
        when = {0: "closes today", 1: "closes tomorrow"}.get(days, f"closes in {days} days")
        return head + f"{when} and has no next step."

    # ---- What the customer's own report says about amounts and stages

    def ask_the_report(self) -> None:
        """Tries each reading of amounts and stages and keeps what every fitting reading has in common."""
        for owners in self._linked():
            points = [p for p in self.points if p["id"] in owners[1]]
            if not points or _product(len(p["options"]) for p in points) > MAX_COMBINATIONS:
                continue
            fits = []
            for combo in itertools.product(*[[o["value"] for o in p["options"]] for p in points]):
                totals = self.outcome(dict(zip((p["id"] for p in points), combo, strict=True)))["totals"]
                if all(t["ok"] for t in totals if t["owner_id"] in owners[0]):
                    fits.append(combo)
            for i, p in enumerate(points):
                p["fits"] = sorted({c[i] for c in fits})
                kind, _, name = p["id"].partition(":")
                names = ", ".join(r["name"] for r in self.rows(
                    "SELECT DISTINCT u.name FROM deal d JOIN deals x USING (deal_id) JOIN users u ON u.user_id = d.owner_id "
                    f"WHERE {'x.stage' if kind == 'stage' else 'd.market'} = ? ORDER BY u.name", name))
                if len(p["fits"]) == 1:
                    label = next(o["label"] for o in p["options"] if o["value"] == p["fits"][0])
                    p["suggestion"] = p["fits"][0]
                    p["reason"] = f'Only "{label}" makes the import match the customer\'s own report for {names}.'
                elif p["fits"] == ["lost", "won"]:
                    word = next((w for w in CLOSED_WORDS if w in name.lower()), None)
                    p["reason"] = f"The customer's report for {names} only adds up if these deals are no longer open."
                    if word:
                        p["suggestion"], why = CLOSED_WORDS[word]
                        p["reason"] += f" {STAGE_LABEL[p['suggestion']]}, because {why}."
                    else:
                        p["reason"] += " It cannot tell won from lost. Ask them."
                elif fits:
                    p["reason"] = f"The customer's report for {names} fits more than one answer. Ask them."
                else:
                    p["reason"] = f"No answer makes the import match the customer's report for {names}. Something else is wrong."

    def _linked(self) -> list[tuple[set[str], set[str]]]:
        """Owners and the amount and stage points their totals hang on, joined where they share a point."""
        ids = {p["id"] for p in self.points if p["id"].split(":")[0] in ("amount", "stage")}
        groups: list[tuple[set[str], set[str]]] = []
        for r in self.rows("SELECT d.owner_id, d.market, x.stage FROM deal d JOIN deals x USING (deal_id)"):
            mine = {f"amount:{r['market']}", f"stage:{r['stage']}"} & ids
            if not mine:
                continue
            new = ({r["owner_id"]}, mine)
            for g in [g for g in groups if g[0] & new[0] or g[1] & new[1]]:
                groups.remove(g)
                new = (new[0] | g[0], new[1] | g[1])
            groups.append(new)
        return groups


def _product(numbers) -> int:
    n = 1
    for x in numbers:
        n *= x
    return n


def run(data: Data, answers: Answers, today: date, *, strict: bool = True) -> dict:
    """With strict off, answers that no longer fit, for instance after a new export, are dropped and listed."""
    desk = Desk(data, today, answers)
    known = {p["id"]: {o["value"] for o in p["options"]} for p in desk.points}
    dropped = [id_ for id_, v in answers.items() if v not in known.get(id_, ())]
    if not strict:
        answers = {id_: v for id_, v in answers.items() if id_ not in dropped}
    for id_, v in answers.items():
        if v not in known.get(id_, ()):
            raise FileError(f"The answer {v[:60]} does not fit the point {id_[:60]}. Take it back and choose again.")
    desk.ask_the_report()
    best = {p["id"]: p["suggestion"] or p["default"] for p in desk.points} | answers
    now = desk.outcome(answers)
    active = [r["user_id"] for r in desk.rows("SELECT user_id FROM users WHERE active ORDER BY user_id")]
    waits: dict[str, list[str]] = {u: [] for u in active}

    def face(out: dict, seller: str) -> tuple:
        return (out["mail"].get(seller), [x["text"] for x in out["lines"].get(seller, [])], out["notes"].get(seller, []),
                [(t["deals"], t["amount"]) for t in out["totals"] if t["owner_id"] == seller])
    for p in desk.points:
        # There can be hundreds of unlikely answers, one for each mailbox. They are worked out only when chosen.
        shown_options = [o for o in p["options"] if o["likely"] or o["value"] == answers.get(p["id"])]
        results = [desk.outcome(best | {p["id"]: o["value"]}) for o in shown_options]
        likely = [r for r, o in zip(results, shown_options, strict=True) if o["likely"]]
        touched = [u for u in active if any(face(r, u) != face(likely[0], u) for r in likely)]
        if p["id"] == "missing:accounts":
            touched = sorted(set(touched) | results[0]["gap"])
        p["sellers"] = [{"id": u, "name": desk.user(u)["name"]} for u in touched]
        p["answer"] = answers.get(p["id"])
        # The seller whose email changes most shows best what is at stake.
        shown = max(touched, key=lambda u: len({str(face(r, u)[:3]) for r in results}), default=None)
        for o in p["options"]:
            o |= {"email": None, "clash": None, "breaks": []}
        for o, r in zip(shown_options, results, strict=True):
            o["email"] = shown and {"seller": desk.user(shown)["name"], "to": r["mail"].get(shown), "notes": r["notes"].get(shown, []),
                                    "lines": [x["text"] for x in r["lines"].get(shown, [])]}
            o["clash"] = next((desk.user(u)["name"] for u, m in r["mail"].items() if m == o["value"] and p["id"] != f"mailbox:{u}"), None)
            o["breaks"] = [t["name"] for t in r["totals"] if not t["ok"]] if p["id"].split(":")[0] in ("amount", "stage") else []
        if p["answer"] is None or (p["answer"] == "wait" and p["id"] == "missing:accounts"):
            for u in touched:
                waits[u].append(p["id"])
    totals = {t["owner_id"]: t for t in now["totals"]}
    used = Counter(now["mail"].values())
    sellers = []
    for u in active:
        to, problem = now["mail"].get(u), ""
        if to and used[to] > 1:
            other = next(desk.user(x)["name"] for x, a in now["mail"].items() if a == to and x != u)
            problem = f"{to} is already the mailbox of {other}."
        elif not to and not any(w.startswith("mailbox:") for w in waits[u]):
            problem = "No mailbox, so there is nobody to send it to."
        else:
            off = [totals[o] for o in sorted(now["feeds"].get(u, set()) | {u}) if o in totals and not totals[o]["ok"]]
            if off and not waits[u]:
                problem = _off(off[0])
        sellers.append({"id": u, "name": desk.user(u)["name"], "market": desk.user(u)["market"], "to": to, "waits_for": waits[u],
                        "problem": problem, "ready": not waits[u] and not problem, "lines": now["lines"].get(u, []),
                        "notes": now["notes"].get(u, [])})

    def order(p: dict) -> tuple:
        """Mailboxes first, since nothing goes out without one. Then what gets some seller ready soonest."""
        soonest = min((len(waits[x["id"]]) for x in p["sellers"]), default=99)
        return p["answer"] is not None, not p["id"].startswith("mailbox:"), soonest, -len(p["sellers"]), p["id"]
    points = sorted(desk.points, key=order)
    return {"today": today.isoformat(), "points": points, "settled": desk.settled, "sellers": sellers, "totals": now["totals"], "dropped": dropped,
            "counts": {k: len(v) for k, v in data.items()}}


def _off(t: dict) -> str:
    if t["unreadable"]:
        ids = t["unreadable"].split(", ")
        names = ", ".join(ids[:5]) + (f" and {len(ids) - 5} more" if len(ids) > 5 else "")
        return f"The amount of {names} cannot be read. Correct it in the deals file, in dollars."
    if t["report_amount"] is None:
        return f"The customer's report has no line for {t['name']}, so the total cannot be compared."
    return (f"The import has {t['deals']} open deals worth ${t['amount']:,.2f} for {t['name']}. "
            f"The customer's report says {t['report_deals']} worth ${t['report_amount']:,.2f}.")

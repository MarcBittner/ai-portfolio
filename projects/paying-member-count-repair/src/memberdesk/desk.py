"""The three figures, the walk between them and the test, for each place of repair."""

from collections import Counter, defaultdict
from datetime import UTC, date, datetime

from memberdesk import experiment, generate, warehouse
from memberdesk.stand_in import AnalyticsStandIn

REPAIRS = ("none", "chart", "warehouse", "source")

STEPS = [
    ("sent_twice", "sent twice: button press and thank-you page"),
    ("card_refused", "card refused, counted anyway"),
    ("member_before", "a member before, came back: not new"),
    ("no_bill_paid", "trial begun, no bill paid"),
    ("bill_in_january", "trial begun, first bill falls in January"),
    ("trial_november", "paid in December, trial begun in November"),
]


def pacific(moment):
    return moment.replace(tzinfo=UTC).astimezone(generate.PACIFIC)


def pacific_ms(ms):
    return datetime.fromtimestamp(ms / 1000, generate.PACIFIC)


def in_month(day: date) -> bool:
    return day.year == generate.MONTH_START.year and day.month == generate.MONTH_START.month


class Month:
    def __init__(self, data: dict):
        tool = AnalyticsStandIn()
        for received, event in data["sends"]:
            tool.send(event, received)
        self.resends = len(data["sends"]) - len(tool.kept)
        db = warehouse.build(tool.kept, data["bills"])
        walk = db.execute("SELECT user_id, messages, in_finance, cause FROM fct_gap_walk ORDER BY user_id").fetchall()
        self.messages = {u: m for u, m, _, _ in walk if m}
        self.finance = {u for u, _, f, _ in walk if f}
        self.causes = {u: c for u, _, _, c in walk}
        self.trials = {u for u, d in db.execute("SELECT user_id, trial_date_pacific FROM fct_trials").fetchall() if in_month(d)}
        first_paid = db.execute("SELECT user_id, paid_at_utc, refunded FROM fct_first_paid_bills").fetchall()
        self.refunded = sum(1 for u, _, refunded in first_paid if refunded and u in self.finance)
        self.leaks_through = warehouse.leak_rows(db)
        cursor = db.execute("SELECT * FROM fct_membership_paid_events ORDER BY time, insert_id")
        names = [c[0] for c in cursor.description]
        self.source_tool = AnalyticsStandIn()
        for row in cursor.fetchall():
            event = dict(zip(names, row, strict=True))
            self.source_tool.send(event, event["time"])
        self.source_count = sum(1 for e in self.source_tool.kept if in_month(pacific_ms(e["time"])))
        self.page_types = dict(db.execute("SELECT insert_id, page_type FROM stg_events WHERE event_type = 'Document Viewed'").fetchall())
        db.close()
        self.events = defaultdict(list)
        for e in tool.kept:
            self.events[e["user_id"]].append(e)
        self.bills = defaultdict(list)
        for b in data["bills"]:
            self.bills[b["user_id"]].append(b)
        self._test = self._count_test({u: paid for u, paid, _ in first_paid})

    def count(self, user: str, repair: str) -> int:
        """What the analytics tool's figure holds for one person."""
        if repair == "source":
            return int(user in self.finance)
        if repair == "chart":
            return int(user in self.messages)
        return self.messages.get(user, 0)

    def _count_test(self, paid_at: dict) -> dict:
        exposed = {}
        for user, events in self.events.items():
            for e in events:
                if e["event_type"] == "Checkout Viewed" and in_month(pacific_ms(e["time"])):
                    version = "new" if '"new"' in e["event_properties"] else "current"
                    exposed.setdefault(user, (version, pacific_ms(e["time"])))
        read = generate.READ_AT.date().toordinal()
        counted = {u: v for u, v in exposed.items() if experiment.days_over(v[1].date().toordinal(), read)}
        limit = experiment.WAIT_DAYS * 86_400_000

        def within(ms, user):
            return 0 <= ms - generate.millis(counted[user][1]) <= limit

        sent = {e["user_id"] for es in self.events.values() for e in es
                if e["event_type"] == "Membership Started" and e["user_id"] in counted and within(e["time"], e["user_id"])}
        paid = {u for u, at in paid_at.items() if u in counted and within(generate.millis(pacific(at)), u)}
        source = {e["user_id"] for e in self.source_tool.kept if e["user_id"] in counted and within(e["time"], e["user_id"])}
        arms = Counter(version for version, _ in counted.values())

        def read_as(yes):
            hits = Counter(counted[u][0] for u in yes)
            return experiment.verdict(hits["current"], arms["current"], hits["new"], arms["new"])

        return {"split": experiment.split_check(arms["current"], arms["new"]), "sent": read_as(sent),
                "paid": read_as(paid), "source": read_as(source), "planned": experiment.planned_size()}

    def view(self, repair: str) -> dict:
        marketing = {"none": len(self.trials), "chart": len(self.trials), "warehouse": len(self.finance), "source": self.source_count}
        analytics = {"none": sum(self.messages.values()), "chart": len(self.messages),
                     "warehouse": sum(self.messages.values()), "source": self.source_count}
        values = [analytics[repair], marketing[repair], len(self.finance)]
        shown = self._test["source" if repair == "source" else "sent"]
        test = {"split": self._test["split"], "shown": shown, "planned": self._test["planned"]}
        if repair == "warehouse":
            test["warehouse"] = self._test["paid"]
        return {
            "repair": repair,
            "figures": self._figures(repair, values),
            "trials": len(self.trials),
            "refunded": self.refunded,
            "walk": self._walk(repair),
            "test": test,
        }

    def _figures(self, repair, values):
        paid_rule = "counts the message “Membership Paid”"
        analytics = {"none": "counts the message “Membership Started”", "chart": "counts each person who sent “Membership Started” once",
                     "warehouse": "counts the message “Membership Started”", "source": paid_rule}
        marketing = {"none": "counts free trials begun", "chart": "counts free trials begun",
                     "warehouse": "reads the tested model: first bills paid", "source": paid_rule}
        finance = "reads the tested model: first bills paid" if repair == "warehouse" else "counts first bills that were paid"
        tools = [("analytics", "Product analytics", analytics[repair]), ("marketing", "Marketing", marketing[repair]),
                 ("finance", "Finance", finance)]
        return [{"id": i, "tool": tool, "rule": rule, "value": value} for (i, tool, rule), value in zip(tools, values, strict=True)]

    def _walk(self, repair):
        if repair == "source":
            return {"steps": []}
        steps = []
        for step_id, label in STEPS:
            if step_id == "sent_twice":
                if repair == "chart":
                    continue
                by_user = {u: 1 - m for u, m in self.messages.items() if m > 1}
            else:
                sign = 1 if step_id == "trial_november" else -1
                by_user = {u: sign for u, c in self.causes.items() if c == step_id}
            if not by_user:
                continue
            chosen = self._choose(step_id, sorted(by_user))
            steps.append({"id": step_id, "label": label, "change": sum(by_user.values()), "persons": len(by_user), "by_user": by_user,
                          "people": [self._person(n + 1, u) for n, u in enumerate(chosen)]})
        return {"steps": steps}

    def _choose(self, step_id, users):
        if step_id == "sent_twice":
            # show one person who needed a second card, if there is one
            second = [u for u in users if any(b["status"] == "card_refused" for b in self.bills[u])]
            plain = [u for u in users if u not in second]
            users = plain[:2] + second[:1] + plain[2:]
        return users[:3]

    def _person(self, number, user):
        lines = []
        for e in self.events[user]:
            at = pacific_ms(e["time"])
            kind = e["event_type"]
            if kind == "Membership Started":
                source = "button press" if "button press" in e["event_properties"] else "thank-you page"
                what = f"web page sends “Membership Started” ({source}), insert_id …{e['insert_id'][-4:]}"
            elif kind == "Trial Started":
                what = "free trial begins"
            elif kind == "Checkout Viewed":
                what = "opens the " + ("new" if '"new"' in e["event_properties"] else "current") + " checkout"
            else:
                what = "opens a " + (self.page_types.get(e["insert_id"]) or "page")
            days_late = (pacific_ms(e["server_upload_time"]) - at).days
            if days_late:
                what += f" (arrived {days_late} days late)"
            lines.append((at, what))
        words = {"card_refused": "card refused", "paid": "first bill paid", "declined": "first bill declined", "refunded": "bill refunded"}
        seen = set()
        for b in sorted(self.bills[user], key=lambda b: b["reported_at"]):
            key = (b["bill_id"], b["status"])
            what = "payment service: " + words[b["status"]]
            if b["product"] == "document":
                what = "payment service: a document bought and paid"
            if key in seen:
                what += " (the same bill, reported a second time)"
            seen.add(key)
            lines.append((pacific(b["bill_time"]), what))
        lines.sort(key=lambda line: line[0])
        return {"label": f"Made-up person {number}",
                "events": [{"at": at.isoformat(), "when": f"{at:%b} {at.day}, {at:%I:%M %p}".replace(" 0", " "), "what": what}
                           for at, what in lines]}

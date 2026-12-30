"""A made-up GPU rental market: who runs, what each second costs, and a ledger that always balances.

All money is integer micro-dollars. State is rebuilt from the visitor's action list, so nothing is shared.
"""

HOUR = 3600
FEE_PERCENT = 20
STORAGE = 20_000  # per instance per hour, billed while it exists, running or paused

HOSTS = {
    "amber": {"gpu": "RTX 4090", "count": 4, "ask": 400_000, "floor": 200_000},
    "birch": {"gpu": "A100", "count": 8, "ask": 1_200_000, "floor": 600_000},
    "cedar": {"gpu": "H100", "count": 2, "ask": 2_400_000, "floor": 1_200_000},
}
START = [
    ("you", "amber", 4, "spot", 240_000),
    ("lab-kite", "birch", 4, "demand", 0),
    ("lab-heron", "birch", 4, "spot", 700_000),
    ("you", "cedar", 2, "spot", 1_300_000),
]
TOPUP = {"you": 6_000_000, "rival": 50_000_000, "lab-kite": 40_000_000, "lab-heron": 25_000_000}


class Refused(ValueError):
    pass


class Market:
    def __init__(self):
        self.now = 0
        self.instances = {}
        self.ledger = []
        self.credit = dict.fromkeys(TOPUP, 0)
        self.reports = []
        self.held = []
        self.offline = set()
        self.seen = set()
        self.log = []
        self.short = {}
        for who, amount in TOPUP.items():
            self.topup(who, amount)
        for who, host, gpus, kind, bid in START:
            self.rent(who, host, gpus, kind, bid)

    def post(self, memo, entries):
        assert sum(entries.values()) == 0
        self.ledger.append({"at": self.now, "memo": memo, "entries": entries})

    def balance(self, account):
        return sum(e["entries"].get(account, 0) for e in self.ledger)

    def topup(self, who, amount):
        if who not in self.credit or not 0 < amount <= 100_000_000:
            raise Refused("a top-up is between $0 and $100")
        self.post(f"{who} buys credit", {f"credit:{who}": amount, "cash": -amount})

    def rent(self, who, host, gpus, kind, bid):
        h = HOSTS.get(host)
        if not h or who not in self.credit or kind not in ("spot", "demand"):
            raise Refused("unknown host, renter or rental kind")
        if not 1 <= gpus <= h["count"]:
            raise Refused(f"{host} has {h['count']} GPUs")
        if kind == "spot" and not h["floor"] <= bid <= 20_000_000:
            raise Refused(f"the lowest bid {host} accepts is ${h['floor'] / 1e6:.2f}")
        if kind == "demand" and gpus + sum(i["gpus"] for i in self.alive(host) if i["kind"] == "demand") > h["count"]:
            raise Refused(f"{host} has no GPUs left for on-demand rentals")
        if self.balance(f"credit:{who}") <= 0:
            raise Refused(f"{who} has no credit")
        if len(self.instances) >= 30:
            raise Refused("this demo stops at 30 instances")
        key = f"i{len(self.instances) + 1}"
        rate = h["ask"] if kind == "demand" else bid
        self.instances[key] = {"id": key, "who": who, "host": host, "gpus": gpus, "kind": kind, "rate": rate,
                               "state": "paused", "since": self.now, "history": [], "billed": []}
        self.schedule(host)

    def alive(self, host):
        return [i for i in self.instances.values() if i["host"] == host and i["state"] != "stopped"]

    def mine(self, key):
        i = self.instances.get(key)
        if not i or i["state"] == "stopped":
            raise Refused("that instance is not there any more")
        return i

    def schedule(self, host):
        free = HOSTS[host]["count"]
        for i in sorted(self.alive(host), key=lambda i: (i["kind"] != "demand", -i["rate"], int(i["id"][1:]))):
            state = "running" if i["gpus"] <= free else "paused"
            free -= i["gpus"] if state == "running" else 0
            if i["history"] and i["state"] != state:
                self.log.append(f"{i['id']} ({i['who']}) on {host}: {state}")
            i["state"] = state
            mark = (self.now, state, i["rate"])
            if i["history"] and i["history"][-1][0] == self.now:
                i["history"][-1] = mark
            elif not i["history"] or i["history"][-1][1:] != mark[1:]:
                i["history"].append(mark)

    def bid(self, key, bid):
        i = self.mine(key)
        floor = HOSTS[i["host"]]["floor"]
        if i["kind"] != "spot" or not floor <= bid <= 20_000_000:
            raise Refused(f"only a spot rental has a bid, and the lowest here is ${floor / 1e6:.2f}")
        i["rate"] = bid
        self.schedule(i["host"])

    def stop(self, key):
        i = self.mine(key)
        i["state"] = "stopped"
        i["history"].append((self.now, "stopped", 0))
        self.log.append(f"{key} ({i['who']}) stopped")
        self.schedule(i["host"])

    def tick(self, minutes):
        if not 1 <= minutes <= 240 or self.now + minutes * 60 > 72 * HOUR:
            raise Refused("time moves 1 to 240 minutes at once, 72 hours in all")
        start, self.now = self.now, self.now + minutes * 60
        for i in list(self.instances.values()):
            if i["state"] == "stopped":
                continue
            r = {"id": f"{i['host']}-{i['id']}-{start}", "instance": i["id"], "start": start, "end": self.now}
            if i["host"] in self.offline:
                self.held.append(r)
            else:
                self.ingest(r)

    def ingest(self, r):
        """A host says an instance existed from start to end. The price and state come from our own record."""
        i = self.instances[r["instance"]]
        out = dict(r, charged=0, seconds=0)
        if r["id"] in self.seen:
            out["result"] = "duplicate: ignored"
        elif r["end"] > self.now or r["start"] < 0 or r["end"] <= r["start"]:
            out["result"] = "rejected: time that has not happened"
        else:
            self.seen.add(r["id"])
            spans = uncovered(r["start"], r["end"], i["billed"])
            owed, parts, seconds = 0, {}, 0
            for a, b in spans:
                for t0, t1, state, rate in segments(i["history"], a, b):
                    per_hour = STORAGE + (rate * i["gpus"] if state == "running" else 0)
                    if state != "stopped":
                        owed += per_hour * (t1 - t0) // HOUR
                        seconds += t1 - t0
                        parts[state] = parts.get(state, 0) + t1 - t0
                i["billed"] = merge(i["billed"] + [(a, b)])
            charged = self.charge(i, owed)
            out.update(charged=charged, seconds=seconds, result="billed" if spans else "already billed: nothing added")
            if parts:
                out["result"] += " " + ", ".join(f"{s // 60} min {k}" for k, s in parts.items())
            if owed > charged:
                out["result"] += f"; ${(owed - charged) / 1e6:.2f} not collected, credit ran out"
        self.reports.append(out)

    def charge(self, i, owed):
        account = f"credit:{i['who']}"
        take = min(owed, max(self.balance(account), 0))
        if take:
            host = take * (100 - FEE_PERCENT) // 100
            self.post(f"usage {i['id']}", {account: -take, f"payout:{i['host']}": host, "fees": take - host})
        if owed > take:
            self.short[i["who"]] = self.short.get(i["who"], 0) + owed - take
        if self.balance(account) <= 0:
            for other in [o for o in self.instances.values() if o["who"] == i["who"] and o["state"] != "stopped"]:
                self.log.append(f"{i['who']} ran out of credit")
                self.stop(other["id"])
        return take

    def link(self, host, up):
        if host not in HOSTS:
            raise Refused("unknown host")
        if not up:
            self.offline.add(host)
            return
        self.offline.discard(host)
        late = [r for r in self.held if self.instances[r["instance"]]["host"] == host]
        self.held = [r for r in self.held if r not in late]
        for r in late:
            self.ingest(r)

    def resend(self):
        sent = [r for r in self.reports if r["charged"]]
        if not sent:
            raise Refused("no billed report yet: move time first")
        self.ingest({k: sent[-1][k] for k in ("id", "instance", "start", "end")})

    def overclaim(self, key):
        i = self.instances.get(key)
        if not i:
            raise Refused("unknown instance")
        self.ingest({"id": f"claim-{len(self.reports)}", "instance": key, "start": self.now, "end": self.now + HOUR})

    def view(self):
        accounts = sorted({a for e in self.ledger for a in e["entries"]})
        balances = {a: self.balance(a) for a in accounts}
        rows = []
        for i in self.instances.values():
            exists = sum(t1 - t0 for t0, t1, state, _ in segments(i["history"], 0, self.now) if state != "stopped")
            billed = sum(t1 - t0 for a, b in i["billed"] for t0, t1, state, _ in segments(i["history"], a, b) if state != "stopped")
            rows.append({k: i[k] for k in ("id", "who", "host", "gpus", "kind", "rate", "state")} | {"exists": exists, "billed": billed})
        hosts = []
        for name, h in HOSTS.items():
            alive = self.alive(name)
            used = sum(i["gpus"] for i in alive if i["state"] == "running")
            spot = [i["rate"] for i in alive if i["kind"] == "spot" and i["state"] == "running"]
            hosts.append({"name": name, **h, "used": used, "online": name not in self.offline,
                          "to_win": h["floor"] if used < h["count"] or not spot else min(spot) + 10_000})
        return {"now": self.now, "hosts": hosts, "instances": rows, "balances": balances,
                "ledger_sum": sum(balances.values()), "entries": self.ledger[-8:][::-1], "reports": self.reports[-8:][::-1],
                "held": len(self.held), "log": self.log[-6:][::-1], "short": self.short}


def merge(spans):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


def uncovered(a, b, covered):
    out = []
    for x, y in covered:
        if y <= a or x >= b:
            continue
        if x > a:
            out.append((a, x))
        a = y
    if a < b:
        out.append((a, b))
    return out


def segments(history, a, b):
    for n, (t, state, rate) in enumerate(history):
        end = history[n + 1][0] if n + 1 < len(history) else b
        t0, t1 = max(a, t), min(b, end)
        if t0 < t1:
            yield t0, t1, state, rate


ACTIONS = {
    "rent": (Market.rent, ("who", "host", "gpus", "kind", "bid")),
    "bid": (Market.bid, ("instance", "bid")),
    "stop": (Market.stop, ("instance",)),
    "tick": (Market.tick, ("minutes",)),
    "topup": (Market.topup, ("who", "amount")),
    "link": (Market.link, ("host", "up")),
    "resend": (Market.resend, ()),
    "overclaim": (Market.overclaim, ("instance",)),
}


def replay(actions):
    market, error = Market(), None
    for n, action in enumerate(actions):
        try:
            method, fields = ACTIONS[action["type"]]
            args = [action[f] for f in fields]
            if any(not isinstance(v, str | int) or (f in ("gpus", "bid", "minutes", "amount") and not isinstance(v, int)) for f, v in zip(fields, args, strict=True)):
                raise Refused("wrong value type")
            method(market, *args)
        except (KeyError, TypeError) as e:
            raise Refused(f"action {n}: missing or unknown field") from e
        except Refused as e:
            if n != len(actions) - 1:
                raise
            error = str(e)
    return market.view() | {"error": error}

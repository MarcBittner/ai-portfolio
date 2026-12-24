"""One review: the three files, the checks and the ledger, held in memory only."""
import csv
import threading
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import duckdb
import yaml

from . import intake, ranges, rules, strength, visits
from .matching import Settings, key, match

MONEY = {"discount_rate": 0.07, "cost_growth": 0.03, "deferral_years": 10, "reinforce_cost": 3800,
         "reinforce_years": 10}
CONTRACT = {"target_poles": None, "target_date": None, "closed_through": None, "results_days": 14,
            "review_date": None}
JOINING = {"position_m": 15, "margin_m": 10, "id_check_m": 30}

STEPS = {"planned": ("Planned", "true", "value_planned"),
         "replace": ("Need replacing now", "decision = 'replace'", "0"),
         "measure": ("Measure first", "decision = 'measure'", "0"),
         "proven": ("Proven to keep", "proven", "value_proven"),
         "used": ("Replacement order really stopped", "used", "value_used"),
         "booked": ("Booked", "booked", "value_booked")}
SIDE = {"still_open": "still_open", "on_paper": "on_paper", "spent_anyway": "spent_anyway",
        "before_result": "before_result", "no_order": "no_order", "reinforced": "reinforced"}

LEDGER_COLUMNS = ("pole_id, circuit, district, planner, planned_year, cost, reason, decision, measured, low, high, "
                  "at_least, source, result_date, order_id, order_type, state, changed_date, due_date, new_date, "
                  "years_moved, proven, used, booked, still_open, spent_anyway, value_proven, value_used, value_booked")


class Refused(Exception):
    """The request is understood but cannot be done in this state."""


def quarter_of(day: date) -> str:
    return f"{day.year}-Q{(day.month + 2) // 3}"


def _percent(x: float) -> str:
    return f"{x * 100:g} %"


def _database() -> duckdb.DuckDBPyConnection:
    # The view reads one row of settings, and nothing may be written to disk, not even a spill file.
    db = duckdb.connect(config={"threads": 1, "memory_limit": "96MB", "temp_directory": ""})
    db.execute((Path(__file__).parent / "ledger.sql").read_text())
    return db


class Workspace:
    def __init__(self, poles: list[dict], plan: list[dict], orders: list[dict], agreed: dict,
                 signed: list[dict] = (), signed_quarters: list[dict] = (), sample: bool = False):
        self.lock = threading.RLock()
        self.is_sample = sample
        self.touched = time.monotonic()
        self.poles = {p["pole_id"]: p for p in poles}
        self.exported = {o["order_id"]: o for o in orders}
        self.signed_quarters = list(signed_quarters)
        self.hand: dict[str, str] = {}
        self.timing: dict[str, float] = {}
        self.late: dict | None = None
        self.assumptions = MONEY | CONTRACT | JOINING | ranges.DEFAULTS | agreed
        self.closed = False
        self.db = _database()
        self._fill("poles", poles, ["pole_id", "circuit", "district", "latitude", "longitude", "result_date"])
        by_key = {key(p): p for p in self.poles}
        self.not_in_poles = [r for r in plan if key(r["pole_id"]) not in by_key]
        self.plan_rows = len(plan)
        self._fill("plan", [r | {"plan_id": r["pole_id"], "pole_id": by_key[key(r["pole_id"])],
                                 "planned_year": int(r["planned_year"])}
                            for r in plan if key(r["pole_id"]) in by_key],
                   ["plan_id", "pole_id", "planned_year", "cost", "reason", "sent_for_check"])
        self.planned = {r[0] for r in self.db.execute("SELECT pole_id FROM plan").fetchall()}
        self._fill_orders(orders)
        self._fill("signed", signed, ["quarter", "pole_id", "cost", "years_moved", "used", "booked"])
        self._settings()
        self.run_match()
        self.run_check()

    @classmethod
    def sample(cls, folder: Path) -> "Workspace":
        def load(kind: str, reader):
            table = intake.read(kind, intake.FILE_NAMES[kind], (folder / intake.FILE_NAMES[kind]).read_text())
            return reader(table, intake.suggest(table))
        agreed = yaml.safe_load((folder / "agreed.yaml").read_text())
        signed, quarters = [], []
        if (folder / "signed_poles.csv").exists():
            with (folder / "signed_poles.csv").open() as f:
                for r in csv.DictReader(f):
                    signed.append(r | {"cost": float(r["cost"]), "used": r["used"] == "1", "booked": r["booked"] == "1",
                                       "years_moved": float(r["years_moved"]) if r["years_moved"] else None})
            with (folder / "signed_quarters.csv").open() as f:
                quarters = [{k: v if k in ("quarter", "signed_on", "closed_through") else float(v)
                             for k, v in r.items()} for r in csv.DictReader(f)]
        w = cls(load("poles", intake.poles), load("plan", intake.plan), load("orders", intake.orders),
                agreed, signed, quarters, sample=True)
        w.folder = folder
        return w

    def copy(self) -> "Workspace":
        """The same review with a state of its own. Rows are shared until one is changed, so a copy is small."""
        new = object.__new__(Workspace)
        vars(new).update({k: dict(v) if isinstance(v, dict) else v for k, v in vars(self).items()},
                         lock=threading.RLock(), touched=time.monotonic(), db=_database())
        for table in ("settings", "poles", "plan", "orders", "matches", "checks", "signed"):
            found = self.db.execute(f"SELECT * FROM {table}")
            names = [d[0] for d in found.description]
            new._fill(table, [dict(zip(names, r, strict=True)) for r in found.fetchall()], names)
        return new

    def late_text(self) -> str:
        return (self.folder / "work_orders_late.csv").read_text()

    def close(self) -> None:
        with self.lock:
            self.closed = True
            self.db.close()

    # Tables

    def _fill(self, table: str, rows: list[dict], columns: list[str]) -> None:
        if not rows:
            return
        types = [t for (t,) in self.db.execute(
            "SELECT data_type FROM duckdb_columns() WHERE table_name = ? ORDER BY column_index", [table]).fetchall()]
        picks = ", ".join(f"unnest(${i + 1}::{t}[])" for i, t in enumerate(types))
        self.db.execute(f"INSERT INTO {table} SELECT {picks}", [[r[c] for r in rows] for c in columns])

    def _fill_orders(self, orders: list[dict]) -> None:
        self._fill("orders", orders, ["order_id", "pole_ref", "latitude", "longitude", "circuit", "district", "planner",
                                      "order_type", "state", "changed_date", "due_date", "new_date"])

    def _settings(self) -> None:
        names = [r[0] for r in self.db.execute(
            "SELECT column_name FROM duckdb_columns() WHERE table_name = 'settings' ORDER BY column_index").fetchall()]
        self.db.execute("DELETE FROM settings")
        self.db.execute(f"INSERT INTO settings VALUES ({', '.join('?' * len(names))})",
                        [self.assumptions[n] for n in names])

    def rows(self, sql: str, values: list | None = None) -> list[dict]:
        found = self.db.execute(sql, values or [])
        names = [d[0] for d in found.description]
        return [dict(zip(names, r, strict=True)) for r in found.fetchall()]

    # The three stages of a review

    def read_counts(self) -> dict:
        n = self.db.execute("SELECT (SELECT count(*) FROM poles), (SELECT count(*) FROM orders)").fetchone()
        return {"poles": n[0], "plan": self.plan_rows, "orders": n[1]}

    def run_match(self) -> dict:
        start = time.perf_counter()
        places = self.rows("SELECT pole_id, lat, lon, circuit FROM poles")
        orders = self.rows("SELECT order_id, pole_ref, lat, lon, circuit FROM orders ORDER BY order_id")
        found = match(places, orders, Settings(**{k: self.assumptions[k] for k in JOINING}), self.hand)
        self.db.execute("DELETE FROM matches")
        self._fill("matches", [vars(m) for m in found], ["order_id", "pole_id", "how", "reason", "metres", "candidates"])
        self.timing["match_seconds"] = time.perf_counter() - start
        return self.match_counts()

    def match_counts(self) -> dict:
        found = dict(self.db.execute("SELECT how, count(*) FROM matches GROUP BY how").fetchall())
        out = {how: found.get(how, 0) for how in ("id", "position", "hand", "ambiguous", "none")}
        out["not_matched"] = out["ambiguous"] + out["none"]
        out["plan_not_in_poles"] = len(self.not_in_poles)
        return out

    def run_check(self) -> dict:
        start = time.perf_counter()
        self.checked = {pole_id: self._check(row) for pole_id, row in self.poles.items()}
        self.timing["check_seconds"] = time.perf_counter() - start
        self.visit = {}
        for pole_id in self.planned:
            self._plan_visit(pole_id)
        self.db.execute("DELETE FROM checks")
        self._fill("checks", list(self.checked.values()),
                   ["pole_id", "decision", "measured", "low", "high", "at_least", "source"])
        return {"poles_checked": len(self.checked), "seconds": self.timing["check_seconds"]}

    def _pole(self, row: dict) -> strength.Pole | None:
        needed = ("species", "length_ft", "pole_class", "conductor_count", "conductor_height_ft", "elevation_ft",
                  "conductor_diameter_in", "conductor_tension_lb", "year_set", "span_back_ft", "span_ahead_ft",
                  "line_angle_deg")
        if any(row[n] is None for n in needed) or row["species"] not in rules.FIBRE_PSI \
                or row["pole_class"] not in rules.TOP_CIRC_IN:
            return None
        if ranges.source(row, "circ") == "assumed" and \
                rules.new_circumference(row["species"], row["length_ft"], row["pole_class"]) is None:
            return None
        return strength.Pole(grade=row["construction_grade"],
                             **{f: row[f] for f in strength.Pole.__slots__ if f != "grade"})

    def _ranges(self, row: dict) -> strength.Ranges:
        return ranges.of(row, self.assumptions, self.assumptions["review_date"].year)

    def _check(self, row: dict) -> dict:
        at_least = strength.limit(row["construction_grade"])
        given = row["model_safety_factor"]
        if given is not None:
            low = high = given
            measured, source = True, "from your model"
        else:
            low, high = strength.corners(self._pole(row), self._ranges(row))
            measured = all(ranges.source(row, n) == "measured" for n in ("circ", "shell"))
            source = "screening check"
        return {"pole_id": row["pole_id"], "decision": strength.decide(low, high, at_least), "measured": measured,
                "low": low, "high": high, "at_least": at_least, "source": source}

    def _unmeasured(self, row: dict) -> list[str]:
        return [n for n in strength.INPUTS if ranges.source(row, n) != "measured"]

    def _plan_visit(self, pole_id: str) -> None:
        self.visit.pop(pole_id, None)
        row = self.poles[pole_id]
        if self.checked[pole_id]["decision"] != "measure":
            return
        v = visits.plan_visit(self._pole(row), self._ranges(row), self._unmeasured(row))
        proof = [n for n in ("circ", "shell") if ranges.source(row, n) != "measured" and n != v["input"]]
        self.visit[pole_id] = v | {"also_record": [visits.WORDS[n][0] for n in proof]}

    # What the page shows. The same predicates give the totals and the lists.

    def summary(self) -> dict:
        parts = []
        for name, (_, where, value) in STEPS.items():
            parts += [f"count(*) FILTER ({where}) AS {name}_n", f"round(coalesce(sum(cost) FILTER ({where}), 0), 2) AS {name}_c",
                      f"round(coalesce(sum({value}) FILTER ({where}), 0), 2) AS {name}_v"]
        for name, where in SIDE.items():
            parts += [f"count(*) FILTER ({where}) AS {name}_n", f"round(coalesce(sum(cost) FILTER ({where}), 0), 2) AS {name}_c",
                      f"round(coalesce(sum(value_proven) FILTER ({where}), 0), 2) AS {name}_v"]
        t = self.rows(f"SELECT {', '.join(parts)} FROM ledger")[0]
        steps = [{"key": k, "label": label, "poles": t[f"{k}_n"], "dollars": t[f"{k}_c"]}
                 for k, (label, _, _) in STEPS.items()]
        side = {k: {"poles": t[f"{k}_n"], "dollars": t[f"{k}_c"], "value": t[f"{k}_v"]} for k in SIDE}
        values = {k: {"poles": t[f"{k}_n"], "dollars": t[f"{k}_c"], "value": t[f"{k}_v"]}
                  for k in ("planned", "proven", "used", "booked")}
        values["agreed"] = self._agreed()
        reinforced = self.db.execute(
            """SELECT coalesce(sum(deferral(cost, s.reinforce_years, s.discount_rate, s.cost_growth)), 0),
                 count(*) * any_value(s.reinforce_cost) FROM ledger CROSS JOIN settings s WHERE reinforced""").fetchone()
        side["reinforced"] |= {"value": reinforced[0], "cost": reinforced[1] or 0}
        groups = self.open_groups()
        by_district = Counter()
        for g in groups:
            by_district[g["district"]] += g["poles"]
        return {"sample": self.is_sample, "steps": steps, "values": values, **side,
                "sentence": self._sentence(side["still_open"]["poles"], by_district),
                "quarter": quarter_of(self.assumptions["review_date"]), "review_date": self.assumptions["review_date"],
                "read": self.read_counts(), "match": self.match_counts(), "timing": self.timing,
                "poles_checked": len(self.checked), "contract": self._contract(), "visits": self.visit_totals(),
                "late_loaded": self.late is not None}

    @staticmethod
    def _sentence(n: int, by_district: Counter) -> str:
        if not n:
            return "No proven pole has an open replacement order."
        name, most = by_district.most_common(1)[0]
        poles = "1 proven pole still has" if n == 1 else f"{n:,} proven poles still have"
        orders = "an open replacement order."
        if len(by_district) == 1:
            return f"{poles} {orders} All are in one district, {name}."
        return f"{poles} {orders} {most:,} of them {'is' if most == 1 else 'are'} in one district, {name}."

    def _agreed(self) -> dict | None:
        target = self.assumptions["target_poles"]
        if target is None:
            return None
        cost, value = self.db.execute(
            """SELECT round(coalesce(any_value(target_poles) * avg(cost), 0), 2),
                 round(coalesce(any_value(target_poles) * avg(value_planned), 0), 2) FROM ledger CROSS JOIN settings""").fetchone()
        return {"poles": int(target), "dollars": cost, "value": value}

    def _contract(self) -> dict:
        days = self.assumptions["results_days"]
        on_time, dated = self.db.execute(
            """SELECT count(*) FILTER (date_diff('day', sent_for_check, result_date) <= ?),
                 count(*) FILTER (sent_for_check IS NOT NULL AND result_date IS NOT NULL) FROM ledger""",
            [days]).fetchone()
        return {"target_date": self.assumptions["target_date"], "planned_rows": self.plan_rows,
                "planned_checked": len(self.planned), "results_days": days, "on_time": on_time, "dated": dated}

    def ledger_rows(self, name: str) -> list[dict]:
        if name in STEPS:
            where = STEPS[name][1]
        elif name in SIDE:
            where = SIDE[name]
        else:
            raise KeyError(name)
        order = "due_date, pole_id" if name == "still_open" else "cost DESC, pole_id"
        rows = self.rows(f"SELECT {LEDGER_COLUMNS} FROM ledger WHERE {where} ORDER BY {order}")
        if name == "measure":
            for r in rows:
                r["visit"] = self.visit[r["pole_id"]]
        return rows

    def visit_totals(self) -> dict:
        return self.rows("""WITH m AS (SELECT cost, sum(cost) OVER (ORDER BY cost DESC, pole_id) AS running,
              sum(cost) OVER () AS total, row_number() OVER (ORDER BY cost DESC, pole_id) AS n
              FROM ledger WHERE decision = 'measure')
            SELECT count(*) AS visits, coalesce(max(total), 0) AS open_amount,
              coalesce(min(n) FILTER (running >= 0.8 * total), 0) AS visits_for_80 FROM m""")[0]

    def open_groups(self) -> list[dict]:
        return self.rows("""SELECT district, planner, count(*) AS poles, round(sum(cost), 2) AS dollars,
              round(sum(value_proven), 2) AS value, min(due_date) AS oldest_due FROM ledger WHERE still_open
              GROUP BY ALL ORDER BY oldest_due, district, planner""")

    def matches(self) -> list[dict]:
        return self.rows("SELECT m.*, o.pole_ref, o.circuit, o.district, o.state FROM matches m "
                         "JOIN orders o USING (order_id) ORDER BY m.how, m.order_id")

    def unmatched(self) -> dict:
        orders = [m for m in self.matches() if m["pole_id"] is None]
        plan = [{"pole_id": r["pole_id"], "row": r["row"], "cost": r["cost"],
                 "reason": f"No pole {r['pole_id']} in the pole list. Correct the plan or the pole list."}
                for r in self.not_in_poles]
        return {"orders": orders, "plan": plan}

    def quarters(self) -> list[dict]:
        now = {r["quarter"]: r for r in self.rows("""
            WITH x AS (
              SELECT g.*, l.proven AS still_proven, l.used AS still_used, q.*,
                deferral(g.cost, q.deferral_years, q.discount_rate, q.cost_growth) AS proven_then,
                deferral(g.cost, least(q.deferral_years, coalesce(g.years_moved, q.deferral_years)),
                  q.discount_rate, q.cost_growth) AS used_then,
                deferral(g.cost, s.deferral_years, s.discount_rate, s.cost_growth) AS proven_now,
                deferral(g.cost, least(s.deferral_years, coalesce(g.years_moved, s.deferral_years)),
                  s.discount_rate, s.cost_growth) AS used_now
              FROM signed g JOIN (SELECT unnest($1::VARCHAR[]) AS q_name, unnest($2::DOUBLE[]) AS discount_rate,
                  unnest($3::DOUBLE[]) AS cost_growth, unnest($4::DOUBLE[]) AS deferral_years) q ON q.q_name = g.quarter
              CROSS JOIN (SELECT discount_rate, cost_growth, deferral_years FROM settings) s
              LEFT JOIN ledger l USING (pole_id))
            SELECT quarter,
              count(*) FILTER (still_proven IS NOT TRUE) AS lost_proof,
              count(*) FILTER (used AND still_proven AND still_used IS NOT TRUE) AS reopened,
              count(*) FILTER (used AND still_used IS NOT TRUE) AS lost_used,
              count(*) FILTER (booked AND still_used IS NOT TRUE) AS lost_booked,
              round(sum(CASE WHEN still_proven THEN proven_now ELSE 0 END - proven_then), 2) AS proven,
              round(coalesce(sum(CASE WHEN still_used THEN used_now ELSE 0 END - used_then) FILTER (used), 0), 2) AS used_value,
              round(coalesce(sum(CASE WHEN still_used THEN used_now ELSE 0 END - used_then) FILTER (booked), 0), 2) AS booked_value
            FROM x GROUP BY quarter""",
            [[q[c] for q in self.signed_quarters]
             for c in ("quarter", "discount_rate", "cost_growth", "deferral_years")])} if self.signed_quarters else {}
        a, out = self.assumptions, []
        for q in self.signed_quarters:
            r = now[q["quarter"]]
            agreed_now = self.db.execute("SELECT deferral(?::DOUBLE, ?::DOUBLE, ?::DOUBLE, ?::DOUBLE)", [
                q["agreed_cost"], a["deferral_years"], a["discount_rate"], a["cost_growth"]]).fetchone()[0]
            agreed_then = self.db.execute("SELECT deferral(?::DOUBLE, ?::DOUBLE, ?::DOUBLE, ?::DOUBLE)", [
                q["agreed_cost"], q["deferral_years"], q["discount_rate"], q["cost_growth"]]).fetchone()[0]
            reasons = []
            for name, words, show in (("discount_rate", "discount rate", _percent), ("cost_growth", "cost growth", _percent),
                                      ("deferral_years", "years deferred", "{:g}".format)):
                if q[name] != a[name]:
                    reasons.append(f"{words} changed from {show(q[name])} to {show(a[name])}")
            if r["reopened"]:
                reasons.append(f"{r['reopened']} stopped order{'s were' if r['reopened'] != 1 else ' was'} reopened")
            if r["lost_proof"]:
                reasons.append(f"{r['lost_proof']} pole{'s are' if r['lost_proof'] != 1 else ' is'} no longer proven")
            out.append({
                "quarter": q["quarter"], "signed_on": q["signed_on"], "closed_through": q["closed_through"],
                "discount_rate": q["discount_rate"], "cost_growth": q["cost_growth"],
                "deferral_years": q["deferral_years"], "agreed_cost": q["agreed_cost"],
                "signed": {k: {"poles": int(q[f"{k}_poles"]), "value": q[f"{k}_value"]}
                           for k in ("agreed", "proven", "used", "booked")},
                "restated": {"agreed": {"poles": 0, "value": round(agreed_now - agreed_then, 2)},
                             "proven": {"poles": -r["lost_proof"], "value": r["proven"]},
                             "used": {"poles": -r["lost_used"], "value": r["used_value"]},
                             "booked": {"poles": -r["lost_booked"], "value": r["booked_value"]}},
                "reasons": reasons})
        return out

    def signed_rows(self) -> list[dict]:
        return self.rows("""SELECT g.*, coalesce(l.proven, false) AS still_proven, coalesce(l.used, false) AS still_used
            FROM signed g LEFT JOIN ledger l USING (pole_id) ORDER BY g.quarter, g.pole_id""")

    def pole(self, pole_id: str) -> dict:
        row = self.poles[pole_id]
        check, p = self.checked[pole_id], self._pole(row)
        out = {"pole_id": pole_id, "check": check, "links": rules.LINKS, "ledger": None, "loads": None,
               "visit": self.visit.get(pole_id),
               "facts": {k: row[k] for k in ("circuit", "district", "length_ft", "pole_class", "species", "year_set",
                                             "construction_grade", "elevation_ft", "result_date")}}
        found = self.rows(f"SELECT {LEDGER_COLUMNS} FROM ledger WHERE pole_id = ?", [pole_id])
        out["ledger"] = found[0] if found else None
        if p is None:
            return out
        span = self._ranges(row)
        worst = strength._corner(p, span, False)
        rule = strength.loading(p.elevation_ft)
        out |= {
            "height_ft": p.height_ft, "rule": vars(rule) | {"wind_mph": strength.mph(rule.round_psf)},
            "loads": [{"name": x.name, "height_ft": x.height_ft, "wind_lb": x.wind_lb, "wind_moment": x.wind_moment,
                       "steady_moment": x.steady_moment} for x in strength.loads(p, worst)],
            "strength": strength.strength(p, worst), "factor": strength.factor(p, worst),
            "wind_at_limit": strength.wind_at_limit(p, worst),
            "ground_diameter_in": worst.circ / 3.141592653589793, "shell_in": worst.shell,
            "inputs": [{"input": n, "name": visits.WORDS[n][0], "unit": visits.WORDS[n][1],
                        "low": span[n][0], "high": span[n][1], "source": ranges.source(row, n),
                        "date": row[ranges.FIELDS[n] + "_date"]}
                       for n in strength.INPUTS if n != "cable" or p.cable_count]}
        return out

    # Changes

    def record(self, pole_id: str, name: str, value: float) -> dict:
        row = self.poles[pole_id]
        if row["model_safety_factor"] is not None:
            raise Refused("This pole has a safety factor from your model. Change it there and load the export again.")
        most = {"circ": 90, "shell": 15, "span": 1500, "angle": 90, "tension": 20000, "cable": 10}[name]
        if name == "circ":
            new = rules.new_circumference(row["species"], row["length_ft"], row["pole_class"])
            if new and value > intake.UNIT_RATIO * new:
                raise Refused(f"{value:g} inches is too large for this class of pole. Is it in centimetres? "
                              f"That would be {value / intake.CM_PER_INCH:.1f} inches.")
        if not (0 if name in ("span", "angle", "tension", "cable") else 0.1) <= value <= most:
            raise Refused(f"The value must be between 0 and {most}.")
        if name == "circ" and value < 10:
            raise Refused("A circumference under 10 inches is not a line pole. Check the value.")
        today, before = self.assumptions["review_date"], self.checked[pole_id]["decision"]
        row = self.poles[pole_id] = dict(row)
        if name == "span":
            row["span_back_ft"] = row["span_ahead_ft"] = value
        else:
            row[ranges.COLUMNS[name]] = value
        row[ranges.FIELDS[name] + "_source"] = "measured"
        row[ranges.FIELDS[name] + "_date"] = today
        row["result_date"] = today
        c = self.checked[pole_id] = self._check(row)
        self.db.execute("UPDATE checks SET decision = ?, measured = ?, low = ?, high = ? WHERE pole_id = ?",
                        [c["decision"], c["measured"], c["low"], c["high"], pole_id])
        self.db.execute("UPDATE poles SET result_date = ? WHERE pole_id = ?", [today, pole_id])
        if pole_id in self.planned:
            self._plan_visit(pole_id)
        return {"pole_id": pole_id, "before": before, "after": c["decision"], "measured": c["measured"],
                "low": c["low"], "high": c["high"], "at_least": c["at_least"], "visit": self.visit.get(pole_id)}

    def match_by_hand(self, order_id: str, pole_ref: str) -> dict:
        by_key = {key(p): p for p in self.poles}
        pole_id = by_key.get(key(pole_ref))
        if order_id not in self.exported:
            raise KeyError(order_id)
        if not pole_id:
            raise Refused(f"There is no pole {pole_ref.strip()} in the pole list.")
        holder = self.db.execute("SELECT order_id FROM matches WHERE pole_id = ?", [pole_id]).fetchone()
        if holder and holder[0] != order_id:
            raise Refused(f"Pole {pole_id} already has order {holder[0]}. One pole can have one order.")
        self.hand[order_id] = pole_id
        self.run_match()
        return {"order_id": order_id, "pole_id": pole_id}

    def stop_orders(self, district: str, planner: str | None = None) -> dict:
        if not self.is_sample:
            raise Refused("This button only works on the sample. Stop your orders in your own work order system, "
                          "then load a new export.")
        rows = self.db.execute(
            """UPDATE orders SET state = 'cancelled', changed_date = ? WHERE order_id IN
                 (SELECT order_id FROM ledger WHERE still_open AND district = ? AND (? IS NULL OR planner = ?))
               RETURNING order_id""",
            [self.assumptions["review_date"], district, planner, planner]).fetchall()
        return {"stopped": len(rows), "district": district}

    def load_late(self, text: str, name: str = "work_orders_late.csv", mapping: dict | None = None) -> dict:
        """Take a later export. Rows that did not change since the last export keep what was marked here."""
        table = intake.read("orders", name, text)
        rows = {r["order_id"]: r for r in intake.orders(table, mapping or intake.suggest(table))}
        told = [c.name for c in intake.ORDERS]

        def said(r: dict) -> list:
            return [r[c] for c in told]
        changed = [i for i, r in rows.items() if i not in self.exported or said(r) != said(self.exported[i])]
        gone = [i for i in self.exported if i not in rows]
        before = {r["order_id"]: r for r in self.rows(
            "SELECT order_id, pole_id, used, booked, state, value_used FROM ledger WHERE order_id IS NOT NULL")}
        if changed or gone:
            self.db.execute("DELETE FROM orders WHERE order_id IN (SELECT unnest(?::VARCHAR[]))", [changed + gone])
            self._fill_orders([rows[i] for i in changed])
        self.exported = rows
        self.run_match()
        after = {r["order_id"]: r for r in self.rows(
            "SELECT order_id, pole_id, district, planner, used, booked, state, changed_date, value_used FROM ledger "
            "WHERE order_id IS NOT NULL")}
        signed = {}
        for quarter, pole_id in self.db.execute(
                "SELECT max(quarter), pole_id FROM signed WHERE used GROUP BY pole_id").fetchall():
            signed[pole_id] = quarter
        out = []
        for i in changed + gone:
            b, a = before.get(i), after.get(i)
            if not a and not b:
                continue
            pole_id = (a or b)["pole_id"]
            out.append({"order_id": i, "pole_id": pole_id, "district": a["district"] if a else "",
                        "planner": a["planner"] if a else "", "was": b["state"] if b else "not matched",
                        "now": a["state"] if a else "not in the export", "changed_date": a["changed_date"] if a else None,
                        "was_booked": bool(b and b["booked"]), "signed_in": signed.get(pole_id),
                        "value_change": (a["value_used"] if a else 0) - (b["value_used"] if b else 0)})
        out.sort(key=lambda r: (r["value_change"], r["order_id"]))
        self.late = {"file": name, "rows": len(rows), "changed": out,
                     "value_change": sum(r["value_change"] for r in out)}
        return self.late

    def set_assumptions(self, changes: dict) -> None:
        old = self.assumptions
        self.assumptions = old | changes
        moved = {k for k in changes if old.get(k) != changes[k]}
        self._settings()
        if moved & JOINING.keys():
            self.run_match()
        if moved & (ranges.DEFAULTS.keys() | {"review_date"}):
            self.run_check()

    def circuits(self) -> list[dict]:
        """Circuit lines as fractions of the drawing, from the coordinates in the pole list."""
        found = self.rows("SELECT coalesce(circuit, '') AS circuit, pole_id, lat, lon FROM poles ORDER BY circuit, lon")
        west, east = min(r["lon"] for r in found), max(r["lon"] for r in found)
        south, north = min(r["lat"] for r in found), max(r["lat"] for r in found)
        marks = {r["pole_id"]: r for r in self.rows("SELECT pole_id, decision, still_open FROM ledger")}
        out: dict[str, dict] = {}
        for r in found:
            c = out.setdefault(r["circuit"], {"circuit": r["circuit"], "points": [], "open": []})
            at = [round((r["lon"] - west) / ((east - west) or 1), 4), round((north - r["lat"]) / ((north - south) or 1), 4)]
            c["points"].append(at)
            if marks.get(r["pole_id"], {}).get("still_open"):
                c["open"].append([r["pole_id"], *at])
        for c in out.values():
            step = max(1, len(c["points"]) // 60)
            c["points"] = c["points"][::step] + c["points"][-1:]
        return list(out.values())


def own_agreement(today: date | None = None) -> dict:
    """Starting point for a customer's own files: no contract target, and books closed to the end of last month."""
    today = today or date.today()
    return {"review_date": today, "closed_through": today.replace(day=1) - timedelta(days=1),
            "target_date": None, "target_poles": None}

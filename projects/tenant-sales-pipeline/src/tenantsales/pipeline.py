"""One night of the pipeline: extract, contract check, incremental merge, footfall, publish."""

import json
from importlib import resources

from . import data, stream
from .engine import Engine

CONTRACT = json.loads(resources.files(__package__).joinpath("contract.json").read_text())

SCENARIOS = {
    "clean": "A normal night",
    "pe_late": "Peru's file does not arrive",
    "pe_renamed": "Peru renames the sales column",
    "co_currency": "Colombia: some stores report in US dollars",
    "cl_bad_rows": "Chile: resent, negative and inflated rows",
    "cl_timeout": "Chile's source times out once",
}

SILVER = {"store_id": "string", "business_date": "string", "net_sales": "double", "tickets": "int"}
INCOMING = {"line": "int", "country": "string", "store_id": "string", "business_date": "string",
            "currency": "string", "net_sales": "double", "tickets": "int"}
STORES = {"store_id": "string", "mall_id": "string", "currency": "string", "base_rent": "double", "rent_pct": "double"}
MALLS = {"mall_id": "string", "name": "string", "country": "string", "currency": "string", "per_usd": "double"}
DOORS = {"event_id": "string", "mall_id": "string", "event_minute": "int", "visitors": "int"}
FOOTFALL = {"mall_id": "string", "hour": "int", "visitors": "int"}


def sql(name: str, **values) -> str:
    return resources.files(__package__).joinpath("sql", f"{name}.sql").read_text().format(**values)


def files_for(scenario: str) -> dict[str, list[dict] | None]:
    """The country files as they land tonight. None means nothing arrived."""
    files: dict[str, list[dict] | None] = {c: data.day_file(c, data.TONIGHT) for c in data.COUNTRIES}
    if scenario == "pe_late":
        files["PE"] = None
    elif scenario == "pe_renamed":
        files["PE"] = [{("ventas_netas" if k == "net_sales" else k): v for k, v in row.items()} for row in files["PE"]]
    elif scenario == "co_currency":
        for row in files["CO"][2:9]:
            row["currency"] = "USD"
            row["net_sales"] = round(row["net_sales"] / 4100.0)
    elif scenario == "cl_bad_rows":
        rows = files["CL"]
        rows[3]["net_sales"] = -rows[3]["net_sales"]
        rows[7]["net_sales"] *= 100
        rows.extend(dict(row) for row in rows[10:14])
        rows.append({**rows[0], "store_id": "CL-9-01"})
    return files


class Pipeline:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self.reset()

    def reset(self) -> None:
        self.silver = data.history()
        self.history_rows = len(self.silver)
        self.run_count = 0
        self.scenario = None
        self.steps: list[dict] = []
        self.quarantine: list[dict] = []
        self.feeds: list[dict] = []
        self.alerts: list[str] = []
        self.merge = {}
        self.doors = {}
        self.footfall: list[dict] = []
        self.gold = self._publish()

    def _step(self, name: str, state: str, detail: str, attempts: int = 1) -> None:
        self.steps.append({"task": name, "state": state, "detail": detail, "attempts": attempts})

    def _publish(self) -> list[dict]:
        self.engine.load("silver", SILVER, self.silver)
        self.engine.load("stores", STORES, data.stores())
        self.engine.load("malls", MALLS, data.malls())
        self.engine.load("footfall", FOOTFALL, self.footfall)
        return self.engine.query(sql(
            "gold", business_date=data.TONIGHT.isoformat(), month_start=data.MONTH_START.isoformat(),
            days=(data.TONIGHT - data.MONTH_START).days + 1,
        ))

    def run(self, scenario: str) -> None:
        """Run tonight again from the state at the end of yesterday."""
        self.silver = [r for r in self.silver if r["business_date"] != data.TONIGHT.isoformat()]
        self._night(scenario, files_for(scenario))

    def load_corrected(self) -> None:
        """Replay tonight with corrected source files. Keys are replaced, so running it twice changes nothing."""
        self._night("clean", files_for("clean"))

    def _night(self, scenario: str, files: dict[str, list[dict] | None]) -> None:
        self.run_count += 1
        self.scenario = scenario
        self.steps, self.alerts, self.feeds = [], [], []
        incoming, blocked, line = [], {}, 0
        for country, rows in files.items():
            if rows is None:
                continue
            missing = [c for c in CONTRACT["columns"] if rows and c not in rows[0]]
            if missing:
                extra = [c for c in rows[0] if c not in CONTRACT["columns"]]
                blocked[country] = f"column {', '.join(missing)} is missing (file has {', '.join(extra)})"
                continue
            for row in rows:
                line += 1
                incoming.append({**row, "line": line, "country": country})
        read = sum(len(rows) for rows in files.values() if rows)
        attempts = 2 if scenario == "cl_timeout" else 1
        self._step("extract_sales_files", "success", f"{read} rows read", attempts)

        self.engine.load("silver", SILVER, self.silver)
        self.engine.load("incoming", INCOMING, incoming)
        self.engine.load("stores", STORES, data.stores())
        checked = self.engine.query(sql(
            "check", business_date=data.TONIGHT.isoformat(), max_times=CONTRACT["max_times_usual_day"]))
        accepted = [r for r in checked if r["reason"] == "ok"]
        self.quarantine = [r for r in checked if r["reason"] != "ok"]
        held = f"{len(self.quarantine)} rows held" + (f", {len(blocked)} file blocked" if blocked else "")
        self._step("check_contract", "warning" if self.quarantine or blocked else "success", held)

        before = {(r["store_id"], r["business_date"]): r["net_sales"] for r in self.silver}
        self.engine.load("accepted", SILVER, accepted)
        self.silver = self.engine.query(sql("merge"))
        inserted = sum((r["store_id"], r["business_date"]) not in before for r in accepted)
        changed = sum(
            before.get((r["store_id"], r["business_date"]), r["net_sales"]) != r["net_sales"] for r in accepted)
        self.merge = {
            "inserted": inserted, "changed": changed, "unchanged": len(accepted) - inserted - changed,
            "incremental_rows_read": read, "full_reload_rows_read": self.history_rows + read,
            "silver_rows": len(self.silver),
        }
        self._step("merge_into_silver", "success", f"{inserted} new, {changed} changed, 1 date partition written")

        events, self.doors = stream.consume(stream.door_events(data.malls(), data.TONIGHT.isoformat()))
        self.engine.load("door_events", DOORS, events)
        self.footfall = self.engine.query(sql("footfall"))
        self._step("count_door_events", "success", f"{self.doors['counted']} events counted")

        self.gold = self._publish()
        self._feed_status(files, blocked)
        self._step("publish_mall_sales", "success", f"{len(self.gold)} malls published")

    def _feed_status(self, files: dict, blocked: dict) -> None:
        sla = CONTRACT["sla_local_time"]
        for code, (name, currency, _) in data.COUNTRIES.items():
            expected = sum(s["country"] == code for s in data.stores())
            stores = {r["store_id"] for r in data.stores() if r["country"] == code}
            landed = sum(
                r["business_date"] == data.TONIGHT.isoformat() and r["store_id"] in stores for r in self.silver)
            held = sum(r["country"] == code for r in self.quarantine)
            if code in blocked:
                state, note = "Blocked", f"Whole file held: {blocked[code]}."
            elif files[code] is None:
                state, note = "Late", f"No file by {sla} local time."
            elif landed < expected:
                state, note = "Incomplete", f"{held} rows held by the contract."
            elif held:
                state, note = "Complete, rows held", f"{held} extra or bad rows held."
            else:
                state, note = "Complete", f"Landed before {sla} local time."
            if landed < expected:
                missing = expected - landed
                self.alerts.append(
                    f"{name}: {missing} of {expected} stores have no sales for {data.TONIGHT.isoformat()}. "
                    f"Their December percentage rent cannot be billed. {note}")
            elif held:
                self.alerts.append(f"{name}: every store landed, {held} rows were held for review.")
            self.feeds.append({"country": name, "currency": currency, "state": state, "note": note,
                               "landed": landed, "expected": expected})

    def snapshot(self) -> dict:
        return {
            "business_date": data.TONIGHT.isoformat(), "run": self.run_count, "scenario": self.scenario,
            "scenarios": SCENARIOS, "contract": CONTRACT, "feeds": self.feeds, "steps": self.steps,
            "alerts": self.alerts, "quarantine": self.quarantine, "merge": self.merge, "doors": self.doors,
            "malls": self.gold,
        }

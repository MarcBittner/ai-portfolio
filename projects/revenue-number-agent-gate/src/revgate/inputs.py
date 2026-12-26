"""Reads what a visitor sends: five small tables as CSV and the contracts as YAML. Nothing in them is ever run."""
import csv
import io
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import yaml

HERE = Path(__file__).parent
MAX_ROWS = 2000
SUBSCRIPTION = ["status", "seats", "price", "period", "currency", "start_date", "end_date"]
COLUMNS = {
    "crm": ["account_id", "billing_id", "firm", "contact_email", *SUBSCRIPTION],
    "billing": ["billing_id", "firm", *SUBSCRIPTION],
    "ledger": ["booking_id", "billing_id", "month", "amount_usd"],
    "rates": ["currency", "usd", "usd_last_month"],
    "notices": ["firm_id", "cause", "sent_on"],
    "loads": ["system", "loaded_at"],
}
KEYS = {"crm": "account_id", "billing": "billing_id", "ledger": "booking_id", "rates": "currency", "loads": "system"}
SYSTEMS = ("crm", "billing", "ledger")
PAIRS = {"crm = billing": ("crm", "billing"), "billing = ledger": ("billing", "ledger")}


class InputError(ValueError):
    pass


def sample() -> dict:
    texts = {f: (HERE / "sample" / f"{f}.csv").read_text() for f in COLUMNS}
    return {**texts, "contracts": (HERE / "sample" / "contracts.yaml").read_text(), "now": "2026-10-05 08:00"}


def moment(text: str) -> datetime:
    try:
        return datetime.strptime(str(text).strip().replace("T", " ")[:16], "%Y-%m-%d %H:%M")
    except ValueError:
        raise InputError(f'"{str(text)[:40]}" is not a date and time like 2026-10-05 08:00.') from None


def _number(text: str, top: str, sign: bool = False) -> Decimal:
    if not re.fullmatch(("-?" if sign else "") + r"\d{1,9}(\.\d{1,6})?", text) or Decimal(text) > Decimal(top):
        raise ValueError(f'"{text[:40]}" is not a number from {"-" + top if sign else "0"} to {top}')
    return Decimal(text)


def _day(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError(f'"{text[:40]}" is not a date like 2026-10-05') from None


def _month(text: str) -> str:
    try:
        return date.fromisoformat(f"{text}-01").isoformat()[:7]
    except ValueError:
        raise ValueError(f'"{text[:40]}" is not a month like 2026-09') from None


def _one_of(*allowed: str):
    def read(text: str) -> str:
        if text not in allowed:
            raise ValueError(f'"{text[:40]}" should be {" or ".join(allowed)}')
        return text
    return read


def _text(value: str) -> str:
    if len(value) > 120:
        raise ValueError("a text is longer than 120 characters")
    return value


def _seats(text: str) -> int:
    if not re.fullmatch(r"\d{1,6}", text):
        raise ValueError(f'"{text[:40]}" is not a number of seats')
    return int(text)


READ = {
    "status": _one_of("active", "cancelled"), "period": _one_of("month", "year"), "seats": _seats,
    "price": lambda t: _number(t, "1000000"), "amount_usd": lambda t: _number(t, "100000000", sign=True),
    "usd": lambda t: _number(t, "10000"), "usd_last_month": lambda t: _number(t, "10000"),
    "start_date": _day, "end_date": lambda t: _day(t) if t else None, "sent_on": _day, "month": _month,
    "loaded_at": moment, "system": _one_of(*SYSTEMS),
}


def table(name: str, text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff").strip()), restkey="", restval=None)
    want = COLUMNS[name]
    if not reader.fieldnames:
        raise InputError(f"The table {name} is empty. It needs the columns {', '.join(want)}.")
    heads = [h.strip() for h in reader.fieldnames]
    missing = [c for c in want if c not in heads]
    if missing:
        raise InputError(f"The table {name} has no column {', '.join(missing)}.")
    reader.fieldnames = heads
    rows, seen = [], set()
    try:
        for raw in reader:
            at = f"Table {name}, line {reader.line_num}"
            if len(rows) >= MAX_ROWS:
                raise InputError(f"The table {name} has more than {MAX_ROWS} rows.")
            if None in raw.values() or "" in raw:
                raise InputError(f"{at}: it has not as many values as there are columns.")
            row = {}
            for column in want:
                try:
                    row[column] = READ.get(column, _text)(raw[column].strip())
                except (ValueError, InputError) as e:
                    raise InputError(f"{at}, {column}: {e}") from None
            key = KEYS.get(name)
            if key and (not row[key] or row[key] in seen):
                raise InputError(f"{at}: {key} {row[key] or 'is empty'}{' is there twice' if row[key] else ''}.")
            seen.add(row.get(key))
            rows.append(row)
    except csv.Error as e:
        raise InputError(f"The table {name} cannot be read as CSV: {e}.") from None
    return rows


class _NoAlias(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            raise InputError("The contracts use a YAML alias (*name). Write the value out instead.")
        return super().compose_node(parent, index)


def _names(value, where: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise InputError(f"In the contracts, {where} should be a list of names.")
    return value


def contracts(text: str) -> dict:
    try:
        doc = yaml.load(text, Loader=_NoAlias)  # noqa: S506 - a SafeLoader without aliases
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        raise InputError(f"The contracts are not valid YAML{f', line {mark.line + 1}' if mark else ''}.") from None
    except InputError:
        raise
    except ValueError:
        raise InputError("The contracts hold a date that does not exist.") from None
    except RecursionError:
        raise InputError("The contracts are nested too deeply.") from None
    if not isinstance(doc, dict) or not isinstance(doc.get("contracts"), dict):
        raise InputError("The contracts need an entry contracts: with crm, billing and ledger under it.")
    out = {"contracts": {}, "agents": []}
    for system in SYSTEMS:
        c = doc["contracts"].get(system)
        if not isinstance(c, dict) or not isinstance(c.get("owner"), str):
            raise InputError(f"The contracts need an entry {system} with an owner.")
        for field in ("fresh_hours", "fix_days"):
            if not isinstance(c.get(field), int) or isinstance(c[field], bool) or not 0 <= c[field] <= 10_000:
                raise InputError(f"In the contract {system}, {field} should be a whole number.")
        signed = c.get("signed")
        if signed is not None and not isinstance(signed, date):
            raise InputError(f"In the contract {system}, signed should be a date, or be left out.")
        out["contracts"][system] = {**{k: c[k] for k in ("owner", "fresh_hours", "fix_days")}, "signed": signed}
    record = doc.get("record")
    if not isinstance(record, dict) or not all(v in SYSTEMS for v in record.values()):
        raise InputError("In the contracts, record should name crm, billing or ledger for each field.")
    may = doc.get("agent_may_write") or {}
    if not isinstance(may, dict) or not all(k in SYSTEMS for k in may):
        raise InputError("In the contracts, agent_may_write should name systems.")
    out["record"] = {str(k): v for k, v in record.items()}
    out["may"] = {k: _names(v, f"agent_may_write {k}") for k, v in may.items()}
    out["personal"] = _names(doc.get("personal") or [], "personal")
    tolerance = doc.get("tolerance_usd", 1)
    if isinstance(tolerance, bool) or not isinstance(tolerance, int | float) or not 0 <= tolerance <= 10_000:
        raise InputError("In the contracts, tolerance_usd should be a number from 0 to 10000.")
    out["tolerance"] = tolerance
    agents = doc.get("agents") or []
    if not isinstance(agents, list) or len(agents) > 12:
        raise InputError("In the contracts, agents should be a list of at most 12.")
    for a in agents:
        if not isinstance(a, dict) or not isinstance(a.get("name"), str):
            raise InputError("In the contracts, each agent needs a name.")
        needs = _names(a.get("needs") or [], f"needs of {a['name'][:60]}")
        if not needs or any(n not in PAIRS for n in needs):
            raise InputError(f"{a['name'][:60]} should need {' or '.join(PAIRS)}.")
        limit = a.get("max_unexplained_percent")
        if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int | float) or not 0 <= limit <= 100):
            raise InputError(f"max_unexplained_percent of {a['name'][:60]} should be a number from 0 to 100.")
        out["agents"].append({"name": a["name"][:60], "does": str(a.get("does") or "")[:200], "needs": needs, "limit": limit})
    return out

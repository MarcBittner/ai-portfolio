"""Pilots as a flat CSV, for people who keep them in a spreadsheet."""
import csv
import io
import re

from pydantic import ValidationError

from .models import MAX_PILOTS, Pilot

TEXT = ["name", "team", "unit_name", "success_name", "claim_basis", "comparison", "value_kind", "takes_from"]
COLUMNS = ["name", "team", "unit_name", "success_name", "claim", "claim_basis", "comparison",
           "ai_units", "ai_successes", "ai_giveaways", "control_units", "control_successes", "control_giveaways",
           "annual_units", "value_kind", "orders_per_success", "minutes_per_success", "hourly_cost", "budget_cut",
           "run_cost", "setup_cost", "build_weeks", "safety_name", "safety_checked", "safety_bad", "safety_limit_pct",
           "takes_from"]
REQUIRED = ["name", "team", "comparison", "ai_units", "ai_successes", "annual_units", "value_kind"]


class BadTable(ValueError):
    pass


def slug(name: str, taken: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:50] or "pilot"
    out, n = base, 2
    while out in taken:
        out, n = f"{base}-{n}", n + 1
    return out


def guard(v):
    # A spreadsheet runs a cell that begins like this as a formula.
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return "'" + v if isinstance(v, str) and v[:1] in "=+-@\t\r" and v else v


def to_csv(pilots: list[Pilot]) -> str:
    names = {p.id: p.name for p in pilots}
    out = io.StringIO()
    w = csv.DictWriter(out, COLUMNS, lineterminator="\n")
    w.writeheader()
    for p in pilots:
        row = {k: getattr(p, k) for k in COLUMNS if hasattr(p, k)}
        for arm in ("ai", "control"):
            for k in ("units", "successes", "giveaways"):
                row[f"{arm}_{k}"] = getattr(getattr(p, arm), k, None)
        for k in ("name", "checked", "bad", "limit_pct"):
            row[f"safety_{k}"] = getattr(p.safety, k, None)
        row["takes_from"] = names.get(p.takes_from)
        w.writerow({k: "" if v is None else guard(v) for k, v in row.items()})
    return out.getvalue()


def from_csv(text: str, explain) -> list[Pilot]:
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise BadTable("The table is empty. Paste the header row and at least one pilot.")
    try:
        first = text.split("\n", 1)[0]
        sep = max(",;\t", key=first.count)
        rows = list(csv.DictReader(io.StringIO(text), delimiter=sep, strict=True))
    except csv.Error as e:
        raise BadTable(f"This is not a readable table: {e}.") from e
    head = [h.strip().lower() for h in (rows[0].keys() if rows else first.split(sep)) if h]
    lacking = [c for c in REQUIRED if c not in head]
    if lacking:
        raise BadTable(f"These columns are missing: {', '.join(lacking)}.")
    if not rows:
        raise BadTable("There is a header row but no pilot below it.")
    if len(rows) > MAX_PILOTS:
        raise BadTable(f"{len(rows)} pilots are too many for one review. The limit is {MAX_PILOTS}.")

    taken: set[str] = set()
    parsed = []
    for n, raw in enumerate(rows, 2):
        if None in raw:
            raise BadTable(f"Row {n} has more cells than the header.")
        row = {}
        for k, v in raw.items():
            k, v = k.strip().lower(), (v or "").strip()
            if k not in COLUMNS or not v:
                continue
            if k in TEXT or k == "safety_name":
                row[k] = v[1:] if v[0] == "'" and v[1:2] and v[1] in "=+-@" else v
                continue
            try:
                row[k] = float(v.replace(",", "").replace("$", "").replace("%", ""))
            except ValueError:
                raise BadTable(f"Row {n}, column {k}: “{v[:40]}” is not a number.") from None
        row["id"] = slug(row.get("name", ""), taken)
        taken.add(row["id"])
        parsed.append((n, row))

    ids = {row["name"].casefold(): row["id"] for _, row in parsed if "name" in row}
    pilots = []
    for n, row in parsed:
        def group(prefix, row=row):
            got = {k[len(prefix) + 1:]: row.pop(k) for k in list(row) if k.startswith(prefix + "_")}
            return got or None
        row["ai"], row["control"], row["safety"] = group("ai"), group("control"), group("safety")
        row["comparison"] = row.get("comparison", "").lower()
        row["value_kind"] = row.get("value_kind", "").lower()
        if row.get("takes_from"):
            up = ids.get(row["takes_from"].casefold())
            if not up:
                raise BadTable(f"Row {n}: takes_from names “{row['takes_from'][:40]}”, which is not in the table.")
            row["takes_from"] = up
        try:
            pilots.append(Pilot(**row))
        except ValidationError as e:
            raise BadTable(f"Row {n}: {explain(e.errors()[0])}") from None
    return pilots

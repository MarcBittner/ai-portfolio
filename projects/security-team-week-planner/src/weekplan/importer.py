"""Read work from a pasted table. Good rows come back ready to add, bad rows come back with the reason."""

import csv
import io

from pydantic import ValidationError

from .models import Item

LISTS = {"needs"}
FLAGS = {"exploited", "launch_fixed", "ai_acts"}
FIELDS = [f for f in Item.model_fields if f != "id"]
MAX_ROWS = 40


class BadTable(ValueError):
    pass


def reason(error: ValidationError) -> str:
    parts = []
    for e in error.errors(include_url=False):
        where = ".".join(str(p) for p in e["loc"] if p != "id")
        text = e["msg"].removeprefix("Value error, ")
        parts.append(f"{where}: {text}" if where else text)
    return "; ".join(parts)


def flag(text: str) -> bool:
    if text.lower() in ("yes", "true", "1", "y"):
        return True
    if text.lower() in ("no", "false", "0", "n"):
        return False
    raise ValueError(f"write yes or no, not “{text[:20]}”")


def read(text: str) -> dict:
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise BadTable("The table is empty")
    first = text.splitlines()[0]
    mark = "\t" if "\t" in first else ";" if first.count(";") > first.count(",") else ","
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter=mark))
    except csv.Error as e:
        raise BadTable(f"The table cannot be read: {e}") from e
    head = [h.strip().lower().replace(" ", "_") for h in rows[0]]
    unknown = [h for h in head if h not in FIELDS]
    if unknown:
        raise BadTable(f"Unknown column: {', '.join(unknown)[:200]}. Known columns: {', '.join(FIELDS)}")
    if len(set(head)) != len(head):
        raise BadTable("A column appears twice")
    missing = [f for f in ("kind", "title", "owner", "needs", "days", "arrived") if f not in head]
    if missing:
        raise BadTable(f"Missing column: {', '.join(missing)}")
    body = [(n, r) for n, r in enumerate(rows[1:], start=2) if any(c.strip() for c in r)]
    if len(body) > MAX_ROWS:
        raise BadTable(f"At most {MAX_ROWS} rows at a time, this has {len(body)}")
    good, bad = [], []
    for n, cells in body:
        try:
            if len(cells) > len(head):
                raise ValueError("more cells than columns")
            raw = {h: c.strip() for h, c in zip(head, cells) if c.strip()}
            for f in LISTS & raw.keys():
                raw[f] = [x.lower() for x in raw[f].replace("+", " ").replace("|", " ").split()]
            for f in FLAGS & raw.keys():
                try:
                    raw[f] = flag(raw[f])
                except ValueError as e:
                    raise ValueError(f"{f}: {e}") from None
            for f in {"kind", "data", "severity", "exposure"} & raw.keys():
                raw[f] = raw[f].lower()
            item = Item.model_validate({"id": f"row{n}", **raw})
            good.append(item.model_dump(mode="json"))
        except ValidationError as e:
            bad.append({"row": n, "why": reason(e)})
        except ValueError as e:
            bad.append({"row": n, "why": str(e)})
    return {"items": good, "rejected": bad}

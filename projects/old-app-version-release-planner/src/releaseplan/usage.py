"""Read the weekly users per app version that a team pastes from its analytics."""
import csv
import io
import re

from .models import Build, Plan


class BadTable(ValueError):
    pass


def number(cell: str, where: str) -> int:
    plain = re.sub(r"[\s_,'\u00a0]", "", cell)
    if not re.fullmatch(r"\d{1,10}(\.0+)?", plain):
        raise BadTable(f'{where}: "{cell.strip()[:40]}" is not a whole number of users.')
    return int(float(plain))


def read_usage(p: Plan, text: str) -> Plan:
    text = text.strip().lstrip("\ufeff")
    if not text:
        raise BadTable("The table is empty. Paste one line per app version, oldest week first.")
    mark = "\t" if "\t" in text else ";" if ";" in text else ","
    try:
        rows = [r for r in csv.reader(io.StringIO(text), delimiter=mark) if any(c.strip() for c in r)]
    except csv.Error:
        rows = []
    if not rows:
        raise BadTable("This cannot be read as a table. Paste plain lines like: iPhone 6.2, 17600, 12900")
    known = {b.name.lower(): b for b in p.builds}
    if rows[0][0].strip().lower() not in known:
        rows = rows[1:]
    if not rows:
        raise BadTable("There is a heading but no app version under it.")
    seen: dict[str, list[int]] = {}
    for r in rows:
        name = r[0].strip()
        if name.lower() not in known:
            raise BadTable(f'"{name[:40]}" is not one of the app versions in this plan: '
                           f"{', '.join(b.name for b in p.builds)}. Add it to the plan as JSON first.")
        if name.lower() in seen:
            raise BadTable(f"{name} is in the table twice.")
        weeks = [number(c, name) for c in r[1:]]
        if not 2 <= len(weeks) <= 12:
            raise BadTable(f"{name} has {len(weeks)} weeks. Give 2 to 12, oldest first.")
        seen[name.lower()] = weeks
    left_out = [b.name for b in p.builds if b.name.lower() not in seen]
    if left_out:
        raise BadTable(f"No line for {', '.join(left_out)}. Every version needs one, use 0 for no users.")
    if len({len(w) for w in seen.values()}) > 1:
        raise BadTable("Some lines have more weeks than others.")
    builds: list[Build] = []
    for b in p.builds:
        users = seen[b.name.lower()]
        builds.append(b.model_copy(update={"users": users, "stuck": min(b.stuck, users[-1])}))
    return Plan.model_validate(p.model_dump() | {"builds": [b.model_dump() for b in builds]})

"""Turns three pasted CSV files into a scenario, with errors that name the file and the line."""
import csv
import io

from pydantic import ValidationError

from .geo import CITIES
from .model import Office, Scenario, Seat
from .tickets import columns, parse_tickets

OFFICE_COLUMNS = {"office": ("office", "location", "site"), "people": ("people", "headcount", "users"),
                  "lat": ("lat", "latitude"), "lon": ("lon", "lng", "longitude")}
SEAT_COLUMNS = {"seat": ("seat", "technician", "tech"), "home": ("home", "home_office", "office", "location"),
                "hours": ("hours", "field_hours", "field hours")}


def problem(e: ValidationError) -> str:
    first = e.errors()[0]
    where = ".".join(str(x) for x in first["loc"] if x != "body")
    text = first["msg"].removeprefix("Value error, ")
    return f"{where}: {text}" if where else text


def table(name: str, text: str, aliases: dict, optional: tuple[str, ...] = ()) -> list[tuple[int, dict[str, str]]]:
    reader = csv.reader(io.StringIO(text))
    try:
        cols = columns(next(reader, []), aliases, optional)
        return [(reader.line_num, {k: row[i].strip() if i < len(row) else "" for k, i in cols.items()})
                for row in reader if any(c.strip() for c in row)]
    except (ValueError, csv.Error) as e:
        raise ValueError(f"{name}: {e}") from None


def read(offices_csv: str, team_csv: str, tickets_csv: str) -> dict:
    offices, team = [], []
    for line, row in table("Offices", offices_csv, OFFICE_COLUMNS, ("lat", "lon")):
        known = CITIES.get(row["office"].split(",")[0].strip().lower())
        if row.get("lat") and row.get("lon"):
            place = row["lat"], row["lon"]
        elif known:
            place = known
        else:
            raise ValueError(f"Offices, line {line}: '{row['office'][:40]}' is not a city this demo knows; "
                             "add lat and lon columns")
        try:
            offices.append(Office(office=row["office"], lat=place[0], lon=place[1], people=row["people"]))
        except ValidationError as e:
            raise ValueError(f"Offices, line {line}: {problem(e)}") from None
    names = {o.office.lower(): o.office for o in offices}
    for line, row in table("Technician seats", team_csv, SEAT_COLUMNS):
        try:
            team.append(Seat(seat=row["seat"], home=names.get(row["home"].lower(), row["home"]), hours=row["hours"]))
        except ValidationError as e:
            raise ValueError(f"Technician seats, line {line}: {problem(e)}") from None
    try:
        Scenario(offices=offices, team=team)
    except ValidationError as e:
        raise ValueError(problem(e)) from None
    try:
        log = parse_tickets(tickets_csv, offices)
    except ValueError as e:
        raise ValueError(f"Tickets: {e}") from None
    if not log.tickets:
        first = f" First problem, line {log.rejected[0]['line']}: {log.rejected[0]['reason']}." if log.rejected else ""
        raise ValueError(f"Tickets: no usable on-site ticket.{first}")
    return {"offices": [o.model_dump() for o in offices], "team": [t.model_dump() for t in team],
            "tickets": len(log.tickets), "remote": log.remote, "filled": log.filled, "unknown": log.unknown,
            "weeks": log.weeks, "rejected": log.rejected[:20], "rejected_count": len(log.rejected)}

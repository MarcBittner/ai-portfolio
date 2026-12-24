"""Reads the seven exports. Column names of common CRMs are recognised; every fault names its file and line."""
import csv
import io

MAX_ROWS = 3000
FILES: dict[str, dict[str, tuple[str, ...]]] = {
    "users": {"user_id": ("owner id", "id"), "name": ("full name", "user name"), "email": ("user email",),
              "active": ("is active", "isactive"), "market": ("team", "region")},
    "mailboxes": {"address": ("primary smtp address", "mail", "email"), "name": ("display name",),
                  "aliases": ("alias", "proxy addresses")},
    "accounts": {"account_id": ("record id", "company id", "id"), "name": ("company name", "account name"),
                 "website": ("company domain name", "domain", "website url"), "market": ("region", "billing region"),
                 "owner_id": ("company owner", "owner", "ownerid")},
    "contacts": {"contact_id": ("record id", "id"), "account_id": ("associated company id", "accountid", "company id"),
                 "name": ("first name", "full name"), "email": ("e-mail",)},
    "deals": {"deal_id": ("record id", "opportunity id", "id"),
              "account_id": ("associated company id", "accountid", "company id"),
              "name": ("deal name", "opportunity name"), "amount": ("value",), "stage": ("deal stage", "stagename"),
              "close_date": ("closedate", "close date"), "created_date": ("create date", "createddate"),
              "owner_id": ("deal owner", "owner", "ownerid"), "next_step": ("nextstep", "next step")},
    "messages": {"mailbox": ("from", "user mailbox"), "contact_email": ("to", "contact"), "date": ("sent", "sent date")},
    "report": {"owner_id": ("deal owner", "owner"), "open_deals": ("open count", "deals"),
               "open_amount": ("pipeline", "amount")},
}
MAY_BE_EMPTY = {"aliases", "website", "next_step", "created_date", "close_date", "amount", "market", "contact_id", "email"}
KEYS = {"users": "user_id", "mailboxes": "address", "accounts": "account_id", "deals": "deal_id", "report": "owner_id"}


class FileError(ValueError):
    """A fault in an export that the person who made it can correct."""


def _key(text: str) -> str:
    return " ".join(text.lower().replace("_", " ").split())


def read(kind: str, text: str) -> list[dict[str, str]]:
    text = text.lstrip("\ufeff")
    sep = max("\t;,", key=text.lstrip().split("\n", 1)[0].count)
    lines, start = [], 1  # each row with the line it starts on, as an editor counts them
    try:
        table = csv.reader(io.StringIO(text), delimiter=sep, strict=True)
        for cells in table:
            if any(c.strip() for c in cells):
                lines.append((start, cells))
            start = table.line_num + 1
    except csv.Error as e:
        raise FileError(f"{kind}: this is not readable CSV ({e}).") from e
    if not lines:
        raise FileError(f"{kind}: the file is empty.")
    titles = lines[0][1]
    head = [_key(h) for h in titles]
    at: dict[str, int] = {}
    for column, others in FILES[kind].items():
        found = [i for name in (_key(column), *others) for i, h in enumerate(head) if h == name]
        if found:
            at[column] = found[0]
    if lost := [c for c in FILES[kind] if c not in at]:
        raise FileError(f"{kind}: no column for {', '.join(lost)}. The first line has: {', '.join(titles)[:200]}.")
    rows, seen = [], {}
    for n, cells in lines[1:]:
        if len(cells) != len(head):
            raise FileError(f"{kind}, line {n}: {len(cells)} values, but the first line names {len(head)} columns.")
        row = {c: cells[i].strip() for c, i in at.items()}
        if gap := [c for c, v in row.items() if not v and c not in MAY_BE_EMPTY]:
            raise FileError(f"{kind}, line {n}: {gap[0]} is empty.")
        if key := KEYS.get(kind):
            if row[key].lower() in seen:
                raise FileError(f"{kind}, line {n}: {key} {row[key]} is already on line {seen[row[key].lower()]}.")
            seen[row[key].lower()] = n
        rows.append(row | {"line": str(n)})
    if not rows:
        raise FileError(f"{kind}: there is no row under the first line.")
    if len(rows) > MAX_ROWS:
        raise FileError(f"{kind}: at most {MAX_ROWS} rows in this demo.")
    return rows

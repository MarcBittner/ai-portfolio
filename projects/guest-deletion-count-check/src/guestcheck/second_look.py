"""Looks for the guest again, after the next night's load.

It shares no function with the code that deletes, reads the tables and never the log.
It works out on its own, from the untouched warehouse, which strings point at the guest."""
import hashlib

import duckdb


def _select(con, sql):
    cursor = con.execute(sql)
    names = [d[0] for d in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def _low(value):
    return str(value or "").strip().lower()


def pointers(before_path, request):
    """(kind, string) pairs that point at this guest and nobody else, and the guest's name."""
    con = duckdb.connect(str(before_path), read_only=True, config={"threads": 1, "memory_limit": "96MB"})
    try:
        sales = _select(con, "select * from landing.ticket_shop_file")
    finally:
        con.close()
    name, email = _low(request["name"]), _low(request["email"])
    phone, guest = _low(request["phone"]), _low(request["guest_no"])
    seeds = [s for s in sales if (guest and _low(s["guest_no"]) == guest)
             or (_low(s["name"]) == name and ((email and _low(s["email"]) == email)
                                              or (phone and _low(s["phone"]) == phone)))]
    numbers = {_low(s["guest_no"]) for s in seeds} - {""}
    phones = {_low(s["phone"]) for s in seeds} - {""}
    theirs = [s for s in sales if _low(s["guest_no"]) in numbers
              or (_low(s["phone"]) in phones and _low(s["name"]) == name)]
    ids = {s["line_id"] for s in theirs}
    rest = [s for s in sales if s["line_id"] not in ids]

    def only_theirs(field, values):
        return {v for v in values if v and v not in {_low(s[field]) for s in rest}}

    emails = {_low(s["email"]) for s in theirs} | {email}
    found = [("email", v) for v in only_theirs("email", emails)]
    found += [("phone", v) for v in only_theirs("phone", {_low(s["phone"]) for s in theirs} | {phone})]
    found += [("guest number", v) for v in only_theirs("guest_no", {_low(s["guest_no"]) for s in theirs})]
    found += [("order number", v) for v in {_low(s["order_no"]) for s in theirs} - {""}]
    if name and name not in {_low(s["name"]) for s in rest}:
        found.append(("name", name))
    # Anyone who has one of the addresses can make this code.
    found += [("code made from the email", "g-" + hashlib.sha256(v.encode()).hexdigest()[:12])
              for v in emails if v]
    return found


def look(before_path, con, request):
    """{"schema.table": {"rows": n, "by": [kinds]}} for every table where the guest can still be found."""
    wanted = pointers(before_path, request)
    tables = con.execute(
        "select table_schema || '.' || table_name from information_schema.tables "
        "where table_name <> 'locked_open_refunds' order by 1").fetchall()
    result = {}
    for (table,) in tables:
        rows, kinds = 0, set()
        for row in _select(con, f"select * from {table}"):
            text = " ".join(_low(v) for v in row.values() if isinstance(v, str))
            hit = {kind for kind, value in wanted if value in text}
            if hit:
                rows += 1
                kinds |= hit
        if rows:
            result[table] = {"rows": rows, "by": sorted(kinds)}
    return result

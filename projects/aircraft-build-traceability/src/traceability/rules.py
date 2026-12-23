"""The release gate: every reason a unit may not ship, computed from the records."""
import sqlite3


def blockers(c: sqlite3.Connection, serial: str) -> list[str]:
    out = []
    installed = {r["pn"]: r for r in c.execute(
        "SELECT i.pn, l.lot, l.status, l.rev FROM installs i JOIN lots l USING (lot) WHERE i.serial=?", (serial,))}
    released = c.execute("SELECT released_by FROM units WHERE serial=?", (serial,)).fetchone()["released_by"]
    for p in c.execute("SELECT * FROM parts ORDER BY rowid"):
        have = installed.get(p["pn"])
        if not have:
            out.append(f"{p['name']} ({p['pn']}) not installed")
            continue
        if have["status"] != "accepted":
            out.append(f"Lot {have['lot']} is {have['status'].replace('_', ' ')}")
        if have["rev"] != p["rev"] and not released:
            out.append(f"{p['name']} is rev {have['rev']}; {p['eco']} requires rev {p['rev']}")
    for n in c.execute("SELECT id, seq FROM ncrs WHERE serial=? AND disposition IS NULL ORDER BY id", (serial,)):
        out.append(f"NCR-{n['id']} open on step {n['seq']}")
    for s in c.execute("SELECT seq, name FROM steps WHERE serial=? AND signed_by IS NULL ORDER BY seq", (serial,)):
        out.append(f"Step {s['seq']} not signed: {s['name']}")
    return out

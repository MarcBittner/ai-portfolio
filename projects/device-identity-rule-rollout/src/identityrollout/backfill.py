"""PostgreSQL script that moves the released partners' events to their new records, or back again."""


def quote(value: str | None) -> str:
    return "NULL" if value is None else "'" + value.replace("'", "''") + "'"


HEAD = """-- {title}
-- Partners: {partners}
-- Events checked: {checked}. Events moved: {moved}.
-- Expects record_event(event_id, record_no), record_alias(old_no, record_no) and
-- correction(event_id, action, amount). A held event has record_no NULL.
-- It changes nothing and stops with an error if the records no longer look as they did in the review.
\\set ON_ERROR_STOP on
BEGIN;
LOCK TABLE record_event IN SHARE ROW EXCLUSIVE MODE;

CREATE TEMP TABLE reviewed (event_id text PRIMARY KEY, was text, becomes text) ON COMMIT DROP;
INSERT INTO reviewed VALUES
{rows};

DO $$
DECLARE wrong int; newer int;
BEGIN
  SELECT count(*) INTO wrong FROM reviewed r LEFT JOIN record_event e USING (event_id)
   WHERE e.event_id IS NULL OR e.record_no IS DISTINCT FROM r.was;
  SELECT count(*) INTO newer FROM record_event e
   WHERE e.record_no IN (SELECT was FROM reviewed UNION SELECT becomes FROM reviewed)
     AND NOT EXISTS (SELECT 1 FROM reviewed r WHERE r.event_id = e.event_id);
  IF wrong + newer > 0 THEN
    RAISE EXCEPTION 'Stopped, nothing changed: % reviewed events differ, % newer events arrived. Review again.',
      wrong, newer;
  END IF;
END $$;

UPDATE record_event e SET record_no = r.becomes
  FROM reviewed r WHERE r.event_id = e.event_id AND r.was IS DISTINCT FROM r.becomes;
"""


def _values(rows: list[tuple]) -> str:
    return ",\n".join("  (" + ", ".join(v if isinstance(v, str) else f"{v:.2f}" for v in r) + ")" for r in rows)


def script(result: dict, undo: bool = False) -> str:
    """Empty when no partner group may switch."""
    go = [g for g in result["groups"] if g["verdict"] == "go"]
    ids = {p for g in go for p in g["phones"]}
    phones = [p for p in result["phones"] if p["id"] in ids]
    if not phones:
        return ""
    events = [e for p in phones for e in p["events"]]
    a, b = ("new", "live") if undo else ("live", "new")
    out = [HEAD.format(
        title="Undo the switch to the new identity rule" if undo else "Switch to the new identity rule",
        # A partner name is pasted text, and a line break in it would end the comment.
        partners=" ".join(", ".join(n for g in go for n in g["partners"]).split()),
        checked=len(events), moved=sum(e["live"] != e["new"] for e in events),
        rows=_values([(quote(e["id"]), quote(e[a]), quote(e[b])) for e in events]))]

    alias, homeless = [], []
    for p in phones:
        for old in p["retired"]:
            heir = next((e["new"] for e in p["events"] if e["live"] == old and e["new"]), None)
            if heir:
                alias.append((quote(old), quote(heir)))
            else:
                homeless.append(old)
    fixes = [(quote(c["event"]), quote(action), c["amount"])
             for p in phones for key, action in (("withdraw", "withdraw certificate"), ("paid_twice", "paid twice"),
                                                 ("owed", "refused but owed"))
             for c in p[key]]
    if undo:
        if alias:
            out.append(f"DELETE FROM record_alias WHERE old_no IN ({', '.join(x[0] for x in alias)});")
        if fixes:
            out.append("DELETE FROM correction WHERE (event_id, action) IN "
                       f"({', '.join(f'({x[0]}, {x[1]})' for x in fixes)});")
    else:
        if alias:
            out.append("-- These retired numbers point to the record that took over.\n"
                       f"INSERT INTO record_alias (old_no, record_no) VALUES\n{_values(alias)};")
        if homeless:
            out.append(f"-- No new number until a person has decided the held events: {', '.join(homeless)}")
        if fixes:
            out.append(f"INSERT INTO correction (event_id, action, amount) VALUES\n{_values(fixes)};")
    out.append("COMMIT;\n")
    return "\n".join(out)

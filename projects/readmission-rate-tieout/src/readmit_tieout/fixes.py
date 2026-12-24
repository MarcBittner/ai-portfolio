"""Edits to the report SQL. Each is a small change to known text, refused when that text is not there."""

import re

LAST_ATTENDING = """JOIN (
  SELECT PAT_ENC_CSN_ID, PROV_ID
  FROM HSP_ATND_PROV
  QUALIFY ROW_NUMBER() OVER (PARTITION BY PAT_ENC_CSN_ID ORDER BY LINE DESC) = 1
) a ON"""


def _edits(cause, definition):
    local = "CONVERT_TIMEZONE('UTC', 'America/Chicago', {0}) AS {1}"
    return {
        "fanout": [("JOIN HSP_ATND_PROV a ON", LAST_ATTENDING)],
        "timezone": [
            (f"    h.{c}{end}\n", "    " + local.format(f"h.{c}", c) + f"{end}\n")
            for c, end in (("HOSP_ADMSN_TIME", ","), ("HOSP_DISCH_TIME", ""))
        ],
        "dropped": [
            ("\nJOIN HSP_ACCT_DX_LIST x", "\nLEFT JOIN HSP_ACCT_DX_LIST x"),
            ("\nJOIN CLARITY_EDG e", "\nLEFT JOIN CLARITY_EDG e"),
        ],
        "planned": [("\n    THEN 1 ELSE 0", "\n     AND n.NEXT_ADMSN_TYPE_C <> 3\n    THEN 1 ELSE 0")],
        "planned_missing": [("\n     AND n.NEXT_ADMSN_TYPE_C <> 3", "")],
        "window": [(re.compile(r"BETWEEN 0 AND \d+"), f"BETWEEN 0 AND {definition.window_days}")],
    }.get(cause, [])


def _apply(sql, edits):
    """The new text and the changed pieces, or None when any piece is missing or appears twice."""
    pieces = []
    for old, new in edits:
        found = old.findall(sql) if isinstance(old, re.Pattern) else [old] * sql.count(old)
        already = bool(new) and new in sql
        if len(found) != 1 or already:
            return None
        sql = sql.replace(found[0], new)
        pieces.append({"before": found[0].strip("\n"), "after": new.strip("\n")})
    return (sql, pieces) if pieces else None


def preview(sql, cause, definition):
    result = _apply(sql.replace("\r\n", "\n"), _edits(cause, definition))
    return result[1] if result else None


def apply_fixes(sql, causes, definition):
    """Returns the new SQL, the causes applied and the causes whose text was not found."""
    sql, done, missing = sql.replace("\r\n", "\n"), [], []
    for cause in causes:
        result = _apply(sql, _edits(cause, definition))
        if result:
            sql = result[0]
            done.append(cause)
        else:
            missing.append(cause)
    return sql, done, missing

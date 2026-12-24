"""Invented sample rows. Each set holds the awkward cases that break a literal conversion."""
TEXT = {"FIRST_NAME", "MIDDLE_NAME", "LAST_NAME", "STATE", "PLAN_CODE", "PLAN_NAME", "STATUS", "CITY", "REGION",
        "CHANNEL", "PHONE", "PAYLOAD", "OLD_CITY", "OLD_STATE", "ACTION"}
NUMBERS = {"ID", "AMOUNT", "LOAD_SEQ", "OLD_ID"}


def rows(columns: str, *values: tuple) -> list:
    return [dict(zip(columns.split(), v)) for v in values]


SOURCES = {
    "staging": rows("ID FIRST_NAME MIDDLE_NAME LAST_NAME STATE",
                    (1, "Ana ", "Q ", "Reyes", " ny"), (2, "Ben ", None, "Ito", "mi"), (3, "Cy ", "", "Okafor", "OH "),
                    (4, None, None, "Park", None), (5, "Dee ", "R ", "Shah", "ny "), (6, "Eli ", None, "Vance", "pa")),
    "lookup": rows("ID PLAN_CODE AMOUNT", (1, "A", 120), (2, "B", 80), (3, "C", 45), (4, "Z", 10), (5, None, 5),
                   (6, "A", 60)),
    "latest": rows("ID STATUS CITY UPDATED_AT LOAD_SEQ", (1, "NEW", "Troy", "2026-03-01", 1),
                   (1, "ACTIVE", "Albany", "2026-05-09", 2), (2, "ACTIVE", "Utica", "2026-02-11", 3),
                   (2, "CLOSED", None, "2026-02-11", 4), (3, "NEW", "Ithaca", "2026-01-20", 5),
                   (3, "HOLD", "Ithaca", "2026-04-02", 6)),
    "rollup": rows("ID REGION CHANNEL AMOUNT", (1, "EAST", "WEB", 100), (2, "EAST", "PHONE", 300),
                   (3, "EAST", "WEB", 50), (4, "WEST", "PHONE", 90), (5, "WEST", "WEB", 0), (6, "WEST", None, 30),
                   (7, "WEST", "WEB", None)),
    "upsert": rows("ID CITY STATE", (1, "Troy", "NY"), (2, "Utica", "NY"), (3, "Colonie", None), (4, "Ithaca", "NY"),
                   (5, None, "PA")),
    "drafted": rows("ID PHONE", (1, "585-555 0101"), (2, "5855550102"), (3, None), (4, "585 555-0103")),
    "custom": rows("ID PAYLOAD", (1, "a"), (2, "b")),
}
LOOKUPS = {
    "REF_PLAN": {"key": "PLAN_CODE", "rows": rows("PLAN_CODE PLAN_NAME", ("A", "Standard"), ("B", "Plus"),
                                                  ("B", "Plus 2024"), ("C", "Basic"))},
    "DIM_ADDRESS": {"key": "OLD_ID", "rows": rows("OLD_ID OLD_CITY OLD_STATE", (1, "Troy", "NY"), (2, "Rome", "NY"),
                                                  (3, "Albany", None), (5, None, "PA"), (5, "Erie", "PA"))},
}

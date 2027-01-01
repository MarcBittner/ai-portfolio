"""A file of six loans whose twelve numbers are added up by hand."""

from morninghold.data import AGREED, write_csv


def _file(name, *rows):
    return write_csv(AGREED[name], [dict(zip(AGREED[name], r)) for r in rows])


APPS = [("A1", "waiting", "bank statement"), ("A2", "waiting", ""), ("A3", "approved", "")]


def files():
    #        loan      status        before   out     off     owed     due    days
    loans = [("000001", "active", "1000.00", "0.00", "0.00", "900.00", "150.00", "40"),
             ("000002", "active", "2000.00", "0.00", "0.00", "1800.00", "220.00", "0"),
             ("000003", "active", "3000.00", "0.00", "0.00", "3000.00", "360.00", "45"),
             ("000004", "active", "500.00", "0.00", "0.00", "500.00", "55.00", "0"),
             ("000005", "active", "0.00", "800.00", "0.00", "800.00", "0.00", "0"),
             ("000006", "written_off", "700.00", "0.00", "700.00", "0.00", "0.00", "0")]
    payments = [("P1", "000001", "2026-12-29", "150.00", "100.00", "10.00", "40.00"),
                ("P2", "000002", "2026-12-29", "220.00", "200.00", "20.00", "0.00")]
    monday = {"loans": _file("loans", *[(x[0], "active", x[2], "0.00", "0.00", x[2], "0.00", "0")
                                        for x in loans if x[0] != "000005"]),
              "payments": _file("payments"), "applications": _file("applications", *APPS),
              "deposits": _file("deposits")}
    tonight = {"loans": _file("loans", *loans), "payments": _file("payments", *payments),
               "applications": _file("applications", *APPS),
               "deposits": _file("deposits", ("D1", "2026-12-29", "370.00"))}
    return monday, tonight


BY_HAND = {"owed": 700_000, "late30": 1, "late_share": 200, "waiting": 2, "received": 37_000,
           "interest": 3_000, "fees": 4_000, "bank": 37_000, "posted": 2, "calls": 2, "paid_out": 1,
           "paper": 1}

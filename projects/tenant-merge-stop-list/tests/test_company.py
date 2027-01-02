import json
from pathlib import Path

from tenantstops.finder import find
from tenantstops.made_up import build

EXPECTED = json.loads((Path(__file__).parents[1] / "data/company/expected_stops.json").read_text())


def test_each_account_stops_exactly_what_was_written_by_hand():
    exports = build().dump()
    for account in ("bookings", "payments", "frontdesk", "reports", "stafftools"):
        want = {(r["who"], r["opens"]) for r in EXPECTED if r["account"] == account}
        got = {(s["who"], s["opens"]) for s in find(exports, account)["stops"]}
        assert got == want, account


def test_what_only_looks_like_use_is_left_out_with_a_reason():
    out = find(build().dump(), "stafftools")
    reasons = " | ".join(x["why"] for x in out["left_out"])
    for word in ("deleted", "refused", "scanner", "archived", "ran out"):
        assert word in reasons
    assert all("legacy-sync" != s["who"].split(":")[1] for s in out["stops"])


def test_server_nobody_listed_is_found_and_called_an_inference():
    out = find(build().dump(), "stafftools")
    server = [s for s in out["stops"] if s["unlisted"]]
    assert len(server) == 1
    assert server[0]["machine"] == "FIN-PRINT-02"
    assert server[0]["notice_date"] == "2027-02-01"
    assert "inference" in server[0]["evidence"]
    later = find(build().dump(), "stafftools", saturday="2027-02-06")
    assert next(s for s in later["stops"] if s["unlisted"])["notice_date"] == "2027-03-01"


def test_a_kind_the_rules_do_not_know_is_never_passed_over():
    out = find(build().dump(), "reports")
    assert [x["name"] for x in out["unknown"]] == ["Number cruncher"]


def test_a_database_with_microsoft_sign_in_has_it_switched_off_first():
    assert find(build().dump(), "bookings")["again"]["database_signin"] == ["Bookings database"]

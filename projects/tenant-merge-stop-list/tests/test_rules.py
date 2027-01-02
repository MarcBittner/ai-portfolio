"""A company of three accounts, small enough to check by hand."""

from tenantstops.exports import Exports
from tenantstops.finder import find
from tenantstops.order import best_order

ST = "Microsoft.Storage/storageAccounts"


def small(shout: bool = False, twin: bool = True):
    x = Exports("small")
    x.account("main", "Main", main=True)
    for key in ("a", "b", "c"):
        x.account(key, key.upper())
    x.resource("a", "filesa", ST, "A files", "Ann, A", cost=1)
    x.resource("b", "appb", "Microsoft.Web/sites", "B app", "Bo, B", runs=True)
    x.resource("c", "filesc", ST, "C files", "Cy, C")
    x.resource("c", "appc", "Microsoft.Web/sites", "C app", "Cy, C", runs=True)
    # B's program opens A's files
    reader = x.app("b/reader", "b", "reader")
    pid = x.service_principal(reader, "a")
    x.grant(pid, "ServicePrincipal", "Storage Blob Data Reader", "filesa", shout=shout)
    x.every(pid, "nightly", account="a", ip=x.res("appb")["properties"]["outboundIpAddresses"])
    if twin:
        # a second program with the same display name, in C, opening C's files only
        other = x.app("c/reader", "c", "reader")
        pid2 = x.service_principal(other, "c")
        x.grant(pid2, "ServicePrincipal", "Storage Blob Data Reader", "filesc", scope="subscription")
        x.every(pid2, "nightly", account="c", ip=x.res("appc")["properties"]["outboundIpAddresses"])
    return x.dump()


def keys(result):
    return [(s["who"], s["opens"], s["caller_account"]) for s in result["stops"]]


def test_a_program_stops_when_what_it_opens_moves_even_though_it_stays():
    assert keys(find(small(), "a")) == [("app:reader", "filesa", "b")]
    assert keys(find(small(), "b")) == []


def test_two_programs_with_one_name_are_two_programs():
    assert keys(find(small(), "c")) == [("app:reader", "filesc", "c")]


def test_ids_in_upper_case_are_the_same_thing():
    assert keys(find(small(shout=True), "a")) == keys(find(small(), "a"))


def test_repaired_twice_only_when_the_opened_thing_moves_first():
    exports = small()
    first_a = best_order(exports, "a")
    first_b = best_order(exports, "b")
    assert first_a["twice"] == 1
    assert first_b["twice"] == 0

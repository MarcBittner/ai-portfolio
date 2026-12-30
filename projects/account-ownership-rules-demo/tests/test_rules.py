from fastapi.testclient import TestClient

from ownrules.api import app

client = TestClient(app)
ALL = {"parent_scope": "global", "inactivity_days": 90, "partner_days": 90}


def run(csv="", **r):
    res = client.post("/api/apply", json={"rules": r, "csv": csv})
    assert res.status_code == 200, res.text
    return res.json()


def row(out, key):
    return next(r for r in out["rows"] if r["id"] == key)


def test_no_rules_moves_nothing():
    s = run()["summary"]
    assert (s["moved"], s["conflicts"]) == (0, 0)
    assert s["split_families_after"] == s["split_families_before"] > 0


def test_global_parent_rule_reaches_across_regions():
    assert row(run(parent_scope="global"), "A02")["new_owner"] == "Avery"
    assert row(run(parent_scope="same_region"), "A02")["new_owner"] == "Elis"


def test_order_decides_between_partner_and_parent():
    first = row(run(**ALL), "A07")
    assert (first["new_owner"], first["rule"]) == ("Fabi", "partner")
    assert first["conflicts"] == ["Parent owns subsidiaries wanted Blake."]
    swapped = row(run(order=["parent", "partner", "inactivity"], **ALL), "A07")
    assert (swapped["new_owner"], swapped["rule"]) == ("Blake", "parent")


def test_idle_account_goes_to_a_rep_of_the_same_region_and_segment():
    a = row(run(inactivity_days=90), "A23")
    assert (a["owner"], a["new_owner"]) == ("Ivo", "Juno")


def test_open_pipeline_and_customers_can_be_protected():
    assert row(run(inactivity_days=90), "A24")["moved"]
    assert not row(run(inactivity_days=90, protect_pipeline=50000), "A24")["moved"]
    assert row(run(inactivity_days=1, protect_customers=False), "A14")["rule"] == "keep"
    assert row(run(inactivity_days=1, protect_customers=False), "A05")["moved"]
    assert not row(run(inactivity_days=1), "A05")["moved"]


def test_summary_and_record_agree_with_the_rows():
    out = run(**ALL)
    s = out["summary"]
    moved = [r for r in out["rows"] if r["moved"]]
    assert s["moved"] == len(moved) > 0
    assert sum(b["pipeline_after"] for b in s["books"]) == sum(r["pipeline"] for r in out["rows"])
    assert f"{len(moved)} of {s['accounts']} accounts change owner" in out["record"]
    assert s["split_families_after"] < s["split_families_before"]


def test_a_visitor_file_is_checked():
    head = client.get("/api/sample.csv").text.splitlines()[0]
    loop = head + "\nX1,One,X2,US,Enterprise,Avery,1,1,no,,\nX2,Two,X1,US,Enterprise,Blake,1,1,no,,"
    for bad, why in ((loop, "loop"), ("id,name\n1,x", "Missing column"),
                     (head + "\nX1,One,,US,Enterprise,Avery,soon,1,no,,", "whole number")):
        res = client.post("/api/apply", json={"csv": bad})
        assert res.status_code == 422 and why in res.json()["detail"]
    own = head + "\nZ1,Mine,,US,Enterprise,Zed,400,10,no,,"
    assert row(run(own, inactivity_days=90), "Z1")["new_owner"] in ("Avery", "Blake")

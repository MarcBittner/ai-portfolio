from datetime import date

from helpers import UR, sample, sample_case, tiny

from listinggate.review import review


def product(rv, name):
    return next(p for p in rv["products"] if p["name"] == name)


def opens(p):
    return {(o["who"], o["table"].split(".")[-1], o["column"]) for o in p["open"]}


def test_unit_readiness_by_hand():
    p = product(review(sample_case()), "Unit Readiness")
    assert p["verdict"] == "hold"
    assert opens(p) == {
        ("readiness_analysts", "unit_readiness", "limiting_condition"),
        ("logistics_planners", "unit_readiness", "full_name"),
        ("logistics_planners", "unit_readiness", "limiting_condition"),
        ("contractor_support", "unit_readiness", "full_name"),
        ("contractor_support", "unit_readiness", "limiting_condition"),
    }
    assert [(b["who"], b["missing"]) for b in p["blocked"]] == [("medical_planners", ["USE SCHEMA"])]
    assert [(w["column"], w["categories"]) for w in p["labels"]] == [("limiting_condition", ["PHI"])]


def test_an_ended_approval_is_named_as_the_reason():
    p = product(review(sample_case()), "Unit Readiness")
    reason = next(o["reason"] for o in p["open"] if o["who"] == "contractor_support" and o["column"] == "full_name")
    assert "AR-204" in reason and "2026-11-30" in reason
    earlier = product(review(sample_case(as_of=date(2026, 11, 30))), "Unit Readiness")
    assert ("contractor_support", "unit_readiness", "full_name") not in opens(earlier)


def test_the_other_products():
    rv = review(sample_case())
    assert opens(product(rv, "Readiness Extract")) == {("training_command", "readiness_extract", "full_name")}
    assert product(rv, "Duty Roster")["verdict"] == "ready"
    parts = product(rv, "Parts Forecast")
    assert parts["verdict"] == "fix"
    assert [(b["who"], b["missing"]) for b in parts["blocked"]] == [("supply_office", ["USE SCHEMA", "SELECT"])]


def test_one_person_combines_two_harmless_groups():
    p = product(review(sample_case()), "Personnel Master")
    assert opens(p) == {("u-3310", "personnel", "home_address")}
    assert "audit_sampling" in p["open"][0]["reason"] and "feed_monitors" in p["open"][0]["reason"]


def test_the_steward_decision_changes_the_count():
    row = f"Unit Readiness,{UR},limiting_condition,None,Accepted,Medical data steward\n"
    p = product(review(sample_case(columns=sample().columns + row)), "Unit Readiness")
    assert p["labels"] == []
    assert opens(p) == {("logistics_planners", "unit_readiness", "full_name"),
                        ("contractor_support", "unit_readiness", "full_name")}


def test_a_label_travels_two_hops_and_stops_at_a_steward_decision():
    sql = "".join(f"CREATE TABLE c.s.{t} (x STRING);" for t in ("a", "b", "d", "e"))
    lineage = "c.s.a,x,c.s.b,x\nc.s.b,x,c.s.d,x\nc.s.d,x,c.s.e,x\n"
    rows = "P,c.s.a,x,PII,Accepted,s\nP,c.s.b,,,,\nP,c.s.d,x,None,Accepted,s\nP,c.s.e,,,,\n"
    p = product(review(tiny(sql, "g,u\n", lineage, rows)), "P")
    assert [(w["table"], w["categories"]) for w in p["labels"]] == [("c.s.b", ["PII"])]


def test_a_tag_without_a_catalog_row_waits_for_the_steward():
    sql = "CREATE TABLE c.s.a (x STRING, y STRING); ALTER TABLE c.s.a ALTER COLUMN x SET TAGS ('classification'='pii');"
    p = product(review(tiny(sql, "", "", "P,c.s.a,y,None,Accepted,s\n")), "P")
    assert [(w["column"], w["source"]) for w in p["labels"]] == [("x", "tag")]
    assert p["verdict"] == "hold"


def test_a_closed_door_is_blocked_only_where_the_column_was_approved():
    p = product(review(sample_case()), "Unit Readiness")
    row = next(r for r in p["rows"] if r["who"] == "medical_planners")
    # AR-202 approves PHI in clear. It says nothing about names.
    assert {c["column"]: c["state"] for c in row["cells"]} == {
        "*": "blocked", "full_name": "none", "limiting_condition": "blocked"}


UNDER_A_VIEW = """CREATE TABLE c.s.t (id STRING, ssn STRING); CREATE VIEW c.pub.v AS SELECT id, ssn FROM c.s.t;
ALTER TABLE c.s.t OWNER TO maker; ALTER VIEW c.pub.v OWNER TO maker;
CREATE FUNCTION c.s.r(v STRING) RETURN NULL;
CREATE POLICY p ON CATALOG c COLUMN MASK c.s.r TO `account users` {but}
FOR TABLES MATCH COLUMNS has_tag_value('classification', 'pii') AS x ON COLUMN x;
ALTER TABLE c.s.t ALTER COLUMN ssn SET TAGS ('classification' = 'pii');
GRANT USE CATALOG ON CATALOG c TO `account users`; GRANT USE SCHEMA ON SCHEMA c.s TO maker;
GRANT USE SCHEMA, SELECT ON SCHEMA c.pub TO g;"""


def test_a_policy_that_leaves_the_view_owner_out_is_pointed_at():
    rows = "P,c.pub.v,id,None,Accepted,s\nP,c.pub.v,ssn,PII,Accepted,s\n"

    def notes(but):
        case = tiny(UNDER_A_VIEW.format(but=but), "g,u1\n", "", rows, "R1,P,g,,Approved,,x\n")
        return " ".join(product(review(case), "P")["notes"])

    assert "use_session_identity" in notes("EXCEPT maker") and "maker" in notes("EXCEPT maker")
    assert "use_session_identity" not in notes("")


def test_who_can_grant_itself_access_is_named():
    files = sample()
    sql = files.sql + "\nGRANT MANAGE ON SCHEMA ops_prod.gold TO `supply_office`;"
    assert any("supply_office holds MANAGE on schema ops_prod.gold" in n for n in review(sample_case(sql=sql))["notes"])

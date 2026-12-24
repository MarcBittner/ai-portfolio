from datetime import date

import pytest
from helpers import AS_OF, ROSTER, UR, sample, sample_case, tiny

from listinggate.case import load_case
from listinggate.planner import StalePlan, apply_plan, make_plan
from listinggate.review import review


def options(plan, column):
    target = next(t for t in plan["targets"] if t["column"] == column)
    return target["chosen"], {o["key"]: o for o in target["options"]}


def verdict(files, name):
    return next(p for p in review(load_case(files, AS_OF))["products"] if p["name"] == name)


def test_names_need_their_own_mask_because_the_obvious_fixes_fail():
    chosen, tried = options(make_plan(sample_case(), "Unit Readiness"), "full_name")
    assert chosen == "own_mask"
    assert "AR-201" in tried["tag"]["reason"]
    assert "phone" in tried["widen"]["reason"] and "readiness_analysts" in tried["widen"]["reason"]
    assert "Still open" in tried["revoke_table"]["reason"]
    assert "AR-203" in tried["revoke_source"]["reason"]
    assert [k for k, o in tried.items() if o["ok"]] == ["own_mask"]


def test_medical_code_gets_a_policy_because_no_policy_covers_phi():
    chosen, tried = options(make_plan(sample_case(), "Unit Readiness"), "limiting_condition")
    assert chosen == "table_policy"
    assert "Still open" in tried["tag"]["reason"]


def test_a_tag_is_enough_where_the_policy_fits():
    plan = make_plan(sample_case(), "Personnel Master")
    assert options(plan, "home_address")[0] == "tag"
    assert len(plan["steps"]) == 1


def test_the_whole_plan_closes_the_product_and_hurts_nobody():
    plan = make_plan(sample_case(), "Unit Readiness")
    assert plan["steps"][-1]["open"] == 0
    assert all(s["cut"] == [] and s["opened"] == [] for s in plan["steps"])
    files = apply_plan(sample(), AS_OF, "Unit Readiness", plan["id"], len(plan["steps"]))
    after = verdict(files, "Unit Readiness")
    assert after["open"] == [] and after["blocked"] == []
    assert after["verdict"] == "hold" and len(after["labels"]) == 1
    row = f"Unit Readiness,{UR},limiting_condition,PHI,Accepted,Medical data steward\n"
    assert verdict(files.model_copy(update={"columns": files.columns + row}), "Unit Readiness")["verdict"] == "ready"
    assert verdict(files, "Readiness Extract")["verdict"] == "ready"
    assert verdict(files, "Duty Roster")["verdict"] == "ready"


def test_a_run_that_stops_halfway_can_be_planned_again_from_there():
    total = len(make_plan(sample_case(), "Unit Readiness")["steps"])
    for stop in range(1, total):
        first = make_plan(sample_case(), "Unit Readiness")
        files = apply_plan(sample(), AS_OF, "Unit Readiness", first["id"], stop)
        second = make_plan(load_case(files, AS_OF), "Unit Readiness")
        assert second["steps"][-1]["open"] == 0, stop
        files = apply_plan(files, AS_OF, "Unit Readiness", second["id"], len(second["steps"]))
        after = verdict(files, "Unit Readiness")
        assert after["open"] == [] and after["blocked"] == [], stop


def test_a_grant_that_lands_after_the_review_stops_the_plan():
    plan = make_plan(sample_case(), "Unit Readiness")
    late = sample()
    late = late.model_copy(update={"sql": late.sql + "GRANT SELECT ON SCHEMA ops_prod.gold TO `contractor_support`;\n"})
    with pytest.raises(StalePlan):
        apply_plan(late, AS_OF, "Unit Readiness", plan["id"], 1)


SWITCH = """CREATE TABLE c.s.t (id STRING, ssn STRING); CREATE TABLE c.s.other (ssn STRING);
CREATE FUNCTION c.s.r(v STRING) RETURN NULL;
CREATE POLICY p ON CATALOG c COLUMN MASK c.s.r TO `account users`
FOR TABLES MATCH COLUMNS has_tag_value('classification', 'pii') AS x ON COLUMN x;
ALTER TABLE c.s.t ALTER COLUMN ssn SET TAGS ('classification' = 'pii');
ALTER TABLE c.s.other ALTER COLUMN ssn SET TAGS ('classification' = 'pii');
GRANT USE CATALOG ON CATALOG c TO `account users`; GRANT USE SCHEMA, SELECT ON SCHEMA c.s TO a, b;
"""


def test_replacing_a_policy_by_a_mask_warns_about_the_step_in_between():
    rows = "P,c.s.t,id,None,Accepted,s\nP,c.s.t,ssn,PII,Accepted,s\nQ,c.s.other,ssn,PII,Accepted,s\n"
    asks = "R1,P,a,PII,Approved,,x\nR2,P,b,,Approved,,x\nR3,Q,a,,Approved,,x\n"
    plan = make_plan(tiny(SWITCH, "a,u1\nb,u2\n", "", rows, asks), "P")
    assert options(plan, "ssn")[0] == "own_mask"
    assert any(s["cut"] for s in plan["steps"][:-1])
    assert all(s["opened"] == [] for s in plan["steps"])
    assert plan["steps"][-1]["cut"] == [] and plan["left"] == []


def test_a_direct_grant_without_approval_is_revoked():
    sql = """CREATE TABLE c.s.t (id STRING); GRANT USE CATALOG ON CATALOG c TO `account users`;
    GRANT USE SCHEMA ON SCHEMA c.s TO a, b; GRANT SELECT ON TABLE c.s.t TO a, b;"""
    plan = make_plan(tiny(sql, "a,u1\nb,u2\n", "", "P,c.s.t,id,None,Accepted,s\n", "R1,P,a,,Approved,,x\n"), "P")
    assert [s["sql"] for s in plan["steps"]] == ["REVOKE SELECT ON TABLE c.s.t FROM `b`"]


def test_nothing_to_do_gives_an_empty_plan():
    plan = make_plan(sample_case(), "Duty Roster")
    assert plan["steps"] == [] and ROSTER not in str(plan["targets"])


def test_when_an_approval_ends_the_mask_must_be_rewritten():
    plan = make_plan(sample_case(), "Unit Readiness")
    assert plan["next_end"] == {"date": "2027-03-31", "request": "AR-201"}
    files = apply_plan(sample(), AS_OF, "Unit Readiness", plan["id"], len(plan["steps"]))
    later = make_plan(load_case(files, date(2027, 4, 1)), "Unit Readiness")
    assert later["open_now"] == 1
    assert options(later, "full_name")[0] == "rewrite"
    assert later["steps"][-1]["open"] == 0

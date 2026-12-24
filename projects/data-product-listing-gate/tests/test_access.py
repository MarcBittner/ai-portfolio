"""Who can read what, worked out by hand from the statements."""

import pytest
from helpers import EXTRACT, PM, ROSTER, UR, sample, sample_case, tiny

from listinggate.access import CLEAR, ERROR, MASKED, Access
from listinggate.sqlread import Unreadable

BASE = "CREATE TABLE c.s.t (id STRING, ssn STRING);\n"
OPEN_DOOR = "GRANT USE CATALOG ON CATALOG c TO g; GRANT USE SCHEMA ON SCHEMA c.s TO g;\n"


def access(sql, groups="g,u1\n"):
    return Access(tiny(sql, groups))


def test_select_alone_is_not_enough():
    a = access(BASE + "GRANT SELECT ON TABLE c.s.t TO g;")
    door = a.read("u1", "c.s.t")
    assert not door.ok
    assert door.missing == ["USE CATALOG", "USE SCHEMA"]


def test_a_schema_grant_reaches_nested_members_and_names_its_line():
    a = access(BASE + "GRANT USE CATALOG ON CATALOG c TO `account users`;\nGRANT USE SCHEMA, SELECT ON SCHEMA c.s TO top;",
               "top,g\ng,u1\n")
    door = a.read("u1", "c.s.t")
    assert door.ok
    assert [(s.privilege, s.grantee, s.line) for s in door.steps] == [
        ("USE CATALOG", "account users", 2), ("USE SCHEMA", "top", 3), ("SELECT", "top", 3)]


def test_revoke_on_the_table_does_not_undo_a_schema_grant():
    sql = BASE + OPEN_DOOR + "GRANT SELECT ON SCHEMA c.s TO g;\nREVOKE SELECT ON TABLE c.s.t FROM g;"
    a = access(sql)
    assert a.read("u1", "c.s.t").ok
    assert any("changed nothing" in n for n in a.ms.notes)


def test_all_privileges_survives_revoking_select():
    a = access(BASE + OPEN_DOOR + "GRANT ALL PRIVILEGES ON SCHEMA c.s TO g; REVOKE SELECT ON SCHEMA c.s FROM g;")
    assert a.read("u1", "c.s.t").ok


def test_schema_owner_does_not_read_the_tables_but_table_owner_does():
    a = access(BASE + OPEN_DOOR + "ALTER SCHEMA c.s OWNER TO g;")
    assert not a.read("u1", "c.s.t").ok
    a = access(BASE + OPEN_DOOR + "ALTER TABLE c.s.t OWNER TO g;")
    assert a.read("u1", "c.s.t").ok


MASK = """CREATE FUNCTION c.s.m(v STRING) RETURN CASE WHEN {when} THEN v ELSE {other} END;
ALTER TABLE c.s.t ALTER COLUMN ssn SET MASK c.s.m;"""


@pytest.mark.parametrize("when,other,state", [
    ("is_account_group_member('g')", "NULL", CLEAR),
    ("is_account_group_member('top')", "NULL", CLEAR),
    ("is_account_group_member('other')", "'***'", MASKED),
    ("NOT is_account_group_member('g')", "'***'", MASKED),
    ("is_account_group_member('other')", "right(v, 4)", MASKED),
    ("is_account_group_member('other')", "right(v, 9)", CLEAR),
    ("is_account_group_member('other')", "upper(v)", CLEAR),
    ("is_account_group_member('other')", "sha2(v, 256)", MASKED),
    ("session_user() = 'u1'", "NULL", CLEAR),
    ("session_user() = 'u2'", "NULL", MASKED),
    # A test on data cannot be decided here, so the open branch counts.
    ("v LIKE '9%'", "NULL", CLEAR),
])
def test_mask_functions_are_read_not_trusted(when, other, state):
    a = access(BASE + MASK.format(when=when, other=other), "top,g\ng,u1\n")
    assert a.column("u1", "c.s.t", "ssn") == state


POLICY = """CREATE FUNCTION c.s.r(v STRING) RETURN NULL;
CREATE POLICY p ON CATALOG c COLUMN MASK c.s.r TO `account users` EXCEPT `boss`
FOR TABLES MATCH COLUMNS has_tag_value('classification', 'pii') AS x ON COLUMN x;
"""
TAG = "ALTER TABLE c.s.t ALTER COLUMN ssn SET TAGS ('classification' = 'pii');\n"


def test_a_policy_only_masks_what_is_tagged():
    assert access(BASE + POLICY).column("u1", "c.s.t", "ssn") == CLEAR
    a = access(BASE + POLICY + TAG, "g,u1\nboss,u2\n")
    assert a.column("u1", "c.s.t", "ssn") == MASKED
    assert a.column("u2", "c.s.t", "ssn") == CLEAR


def test_two_different_masks_stop_the_read_for_who_gets_both():
    own = MASK.format(when="is_account_group_member('g')", other="NULL")
    a = access(BASE + POLICY + TAG + own, "g,u1\nboss,u2\n")
    assert a.column("u1", "c.s.t", "ssn") == ERROR
    assert a.column("u2", "c.s.t", "ssn") == MASKED


def test_a_view_opens_a_table_its_reader_cannot_open():
    sql = BASE + """CREATE VIEW c.pub.v AS SELECT id, ssn AS number FROM c.s.t;
    ALTER TABLE c.s.t OWNER TO owner1; ALTER VIEW c.pub.v OWNER TO owner1;
    GRANT USE CATALOG ON CATALOG c TO `account users`; GRANT USE SCHEMA ON SCHEMA c.s TO owner1;
    GRANT USE SCHEMA, SELECT ON SCHEMA c.pub TO g;"""
    a = access(sql, "g,u1\n")
    assert not a.read("u1", "c.s.t").ok
    assert a.read("u1", "c.pub.v").ok
    assert a.column("u1", "c.pub.v", "number") == CLEAR
    masked = access(sql + POLICY + TAG, "g,u1\n")
    assert masked.column("u1", "c.pub.v", "number") == MASKED


def test_a_view_fails_when_its_owner_lost_the_table():
    a = access(BASE + """CREATE VIEW c.pub.v AS SELECT id FROM c.s.t; ALTER VIEW c.pub.v OWNER TO gone;
    GRANT USE CATALOG ON CATALOG c TO `account users`; GRANT USE SCHEMA, SELECT ON SCHEMA c.pub TO g;""")
    door = a.read("u1", "c.pub.v")
    assert not door.ok and "gone" in door.missing[0]


def test_sample_reads():
    a = Access(sample_case())
    assert a.column("contractor_support", UR, "full_name") == CLEAR
    assert a.column("training_command", EXTRACT, "full_name") == CLEAR
    assert a.column("readiness_analysts", ROSTER, "phone") == MASKED
    assert a.read("medical_planners", UR).missing == ["USE SCHEMA"]
    assert not a.read("audit_sampling", PM).ok
    assert not a.read("feed_monitors", PM).ok
    assert a.read("u-3310", PM).ok


@pytest.mark.parametrize("extra,say", [
    ("GRANT SELECT ON TABLE ops_prod.gold.nowhere TO x;", "nowhere"),
    ("GRANT SELECT ON TABLE gold.unit_readiness TO x;", "catalog.schema.table"),
    ("DROP TABLE ops_prod.gold.unit_readiness;", "DROP TABLE"),
    ("GRANT FLY ON TABLE ops_prod.gold.unit_readiness TO x;", "FLY"),
    ("DENY SELECT ON TABLE ops_prod.gold.unit_readiness TO x;", "DENY"),
    ("GRANT SELECT ON TABLE ops_prod.gold.unit_readiness TO 'x", "never closed"),
    ("ALTER TABLE ops_prod.gold.unit_readiness ALTER COLUMN nope SET TAGS ('a' = 'b');", "nope"),
    ("ALTER TABLE ops_prod.gold.unit_readiness ALTER COLUMN full_name SET MASK ops_prod.gov.no;", "ops_prod.gov.no"),
])
def test_what_cannot_be_read_stops_with_its_line(extra, say):
    sql = sample().sql
    with pytest.raises(Unreadable) as e:
        sample_case(sql=sql + extra)
    assert say in e.value.message
    assert e.value.file == "unity_catalog.sql"
    assert e.value.line == sql.count("\n") + 1

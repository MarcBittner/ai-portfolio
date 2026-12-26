from datetime import UTC, date, datetime

import pytest

from auditodds.records import BadFile, Table, approval, changes, contracts, findings, leavers, vendors

TODAY = date(2026, 11, 16)


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def test_approval_rule():
    friday = at("2026-03-06T17:00")
    assert approval("ana", "ben", at("2026-03-06T16:59"), friday, False) == ""
    assert approval("ana", "Ana", at("2026-03-06T16:00"), friday, False) == "Approved by its own author"
    assert approval("ana", "", None, friday, True) == "Nobody approved it"
    assert approval("ana", "ben", at("2026-03-06T20:00"), friday, False) == "Approved 3 h after deploy"
    # Two working days after a Friday evening is Tuesday evening.
    assert approval("ana", "ben", at("2026-03-10T17:00"), friday, True) == ""
    assert "not within 2 working days" in approval("ana", "ben", at("2026-03-10T17:01"), friday, True)


def test_a_review_dated_today_does_not_cure_a_change_from_march():
    row = "C1,api,ana,ben,2026-11-16T09:00Z,2026-03-06T17:00Z,pass,2026-03-06T16:00Z,no"
    head = "id,repo,author,approver,approved_at,deployed_at,scan,scan_at,emergency\n"
    a, b = changes(Table("changes", head + row), TODAY)
    assert (a.ok, a.reason) == (False, "Approved 255 days after deploy")
    assert b.ok


@pytest.mark.parametrize(
    "scan,when,why",
    [
        ("pass", "2026-03-06T16:00Z", ""),
        ("pass", "2026-03-06T18:00Z", "Scanned 1 h after deploy"),
        ("pass", "", "No time on record for the scan"),
        ("fail", "2026-03-06T16:00Z", "Deployed although the scan failed"),
        ("skipped", "", "The scan did not run"),
    ],
)
def test_scan_rule(scan, when, why):
    head = "id,repo,author,approver,approved_at,deployed_at,scan,scan_at,emergency\n"
    row = f"C1,api,ana,ben,2026-03-06T16:00Z,2026-03-06T17:00Z,{scan},{when},no"
    assert changes(Table("changes", head + row), TODAY)[1].reason == why


def test_leaver_rule():
    text = (
        "id,person,left_at,removed_at\n"
        "L1,A,2026-05-01T17:00Z,2026-05-02T17:00Z\n"
        "L2,B,2026-05-01T17:00Z,2026-05-02T17:01Z\n"
        "L3,C,2026-05-01T17:00Z,\n"
        "L4,D,2026-11-16T17:00Z,\n"
    )
    got = {i.id: i.reason for i in leavers(Table("leavers", text), TODAY)}
    assert got == {"L1": "", "L2": "Access removed after 24 h 1 min", "L3": "Access is still open"}


def test_finding_rule_and_a_late_risk_acceptance():
    text = (
        "id,title,severity,found_at,fixed_at,accepted_at\n"
        "V1,a,critical,2026-05-01,2026-05-08,\n"
        "V2,b,critical,2026-05-01,2026-05-09,\n"
        "V3,c,high,2026-05-01,,2026-05-31\n"
        "V4,d,high,2026-05-01,,2026-06-02\n"
        "V5,e,high,2026-10-20,,\n"
        "V6,f,low,2025-01-01,,\n"
        "V7,g,high,2026-10-10,,\n"
    )
    got = {i.id: (i.day.isoformat(), i.reason) for i in findings(Table("findings", text), TODAY)}
    assert got == {
        "V1": ("2026-05-08", ""),
        "V2": ("2026-05-08", "Fixed 1 day late"),
        "V3": ("2026-05-31", ""),
        "V4": ("2026-05-31", "Risk accepted 2 days after the deadline"),
        "V7": ("2026-11-09", "Open, 7 days past its deadline"),
    }


def test_vendor_rule():
    text = "id,vendor,due_at,reviewed_at\nN1,a,2026-05-01,2026-05-01\nN2,b,2026-05-01,2026-05-03\nN3,c,2026-12-10,\n"
    a, b, c = vendors(Table("vendors", text), TODAY)
    assert (a.ok, b.reason, c.pending) == (True, "Reviewed 2 days late", True)


@pytest.mark.parametrize(
    "key,text,why",
    [
        ("leavers", "", "Leavers: the first line needs a column named id"),
        ("leavers", "id,person,left_at,removed_at\nL1,A,soon,\n", "Leavers, line 2: left_at must look like"),
        ("leavers", "id,person,left_at,removed_at\nL1,A,2026-01-01,\nL1,B,2026-01-01,\n", "line 3: L1 is listed twice"),
        ("leavers", 'id,person,left_at,removed_at\nL1,"A,2026-01-01,\n', "Leavers, line"),
        ("contracts", "customer,yearly_usd,needs_by,no_gap,clean_opinion\nA,lots,,no,no\n", "line 2: yearly_usd"),
        ("contracts", "customer,yearly_usd,needs_by,no_gap,clean_opinion\nA,1,,maybe,no\n", "no_gap must be yes or no"),
    ],
)
def test_bad_files_name_the_line(key, text, why):
    with pytest.raises(BadFile, match=why.replace("(", r"\(")):
        table = Table(key, text)
        (contracts(table) if key == "contracts" else leavers(table, TODAY))

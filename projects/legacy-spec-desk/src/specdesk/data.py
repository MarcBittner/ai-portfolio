"""Invented legacy purchase-request application and the decisions it recorded."""

RULES = """' Purchase request approval, last edited long ago.
' Requests over 5000 need a director.
IF request.amount > 10000 THEN REQUIRE "director"
' New vendors over 1000 need procurement.
IF request.amount > 1000 AND request.vendor_new = TRUE THEN REQUIRE "procurement"
IF request.category = "software" THEN REQUIRE "security"
IF requester.id = approver.id THEN REJECT "self approval"
"""

SCHEMA = """CREATE TABLE request (
  amount DECIMAL NOT NULL CHECK (amount > 0),
  category VARCHAR NOT NULL,
  cost_center VARCHAR NOT NULL,
  vendor_new BOOLEAN NOT NULL
);
"""


def _case(n, amount, category, cc, vendor_new, approvals, requester="u1", approver="u9", rejected=False):
    return {
        "id": f"run-{n:02d}",
        "input": {"request": {"amount": amount, "category": category, "cost_center": cc, "vendor_new": vendor_new},
                  "requester": {"id": requester}, "approver": {"id": approver}},
        "outcome": {"approvals": approvals, "rejected": rejected},
    }


CASES = [
    _case(1, 240, "office", "OPS", False, []),
    _case(2, 900, "office", "OPS", True, []),
    _case(3, 1000, "travel", "SALES", True, []),
    _case(4, 1001, "travel", "SALES", True, ["procurement"]),
    _case(5, 4800, "hardware", "ENG", False, []),
    _case(6, 7200, "hardware", "ENG", False, []),
    _case(7, 9900, "hardware", "OPS", True, ["procurement"]),
    _case(8, 10000, "hardware", "ENG", False, []),
    _case(9, 10001, "hardware", "ENG", False, ["director"]),
    _case(10, 18500, "office", "OPS", False, ["director"]),
    _case(11, 300, "software", "ENG", False, ["security"]),
    _case(12, 2500, "software", "ENG", True, ["procurement", "security"]),
    _case(13, 15000, "software", "ENG", True, ["director", "procurement", "security"]),
    _case(14, 120, "office", "OPS", False, [], "u9", "u9", True),
    _case(15, 2000, "hardware", "CAPEX", False, ["finance"]),
    _case(16, 6400, "hardware", "CAPEX", False, ["finance"]),
    _case(17, 800, "travel", "SALES", False, []),
]

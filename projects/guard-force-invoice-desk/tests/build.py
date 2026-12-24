"""One post, one night, one officer: small enough to work out on paper."""
from guardforce.engine import review
from guardforce.tables import read_case

HEAD = {
    "posts": "post,name,site,critical,headcount,days,start,end,rate,requires",
    "credentials": "officer,credential,valid_from,valid_to,reference",
    "records": "officer,post,clock_in,clock_out,source",
    "approvals": "ref,post,from,to,extra_officers,overtime",
    "outages": "site,from,to,reference",
    "invoice": "line,officer,post,start,end,hours,type,rate,amount",
}
TERMS = {"period_start": "2026-12-07 06:00", "period_days": 7, "received": "2026-12-14", "invoice_number": "T-1"}
SHIFT = "2026-12-08 22:00,2026-12-09 06:00"


def make(terms=None, rulings=None, **rows):
    base = {
        "posts": ["G,Gate,North,yes,1,Tue,22:00,06:00,60.00,guard_card"],
        "credentials": ["1,guard_card,2026-01-01,2027-01-01,", "2,guard_card,2026-01-01,2027-01-01,"],
        "records": [f"1,G,{SHIFT},reader"],
        "invoice": [f"1,1,G,{SHIFT},8,REG,60.00,480.00"],
    }
    base.update(rows)
    tables = {k: "\n".join([HEAD[k], *base.get(k, [])]) for k in HEAD}
    return {"tables": tables, "terms": {**TERMS, **(terms or {})}, "rulings": rulings or []}


def run(**kw):
    return review(read_case(make(**kw)))


def reasons(result):
    return {f["reason"]: f["cents"] for f in result["findings"]}


def money(result):
    m = result["money"]
    assert m["billed"] == m["payable"] + m["disputed"] + m["held"]
    return m["payable"], m["disputed"], m["held"]

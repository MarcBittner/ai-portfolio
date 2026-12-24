from datetime import date

from weekplan.models import Answer, Setup

MON = date(2027, 1, 11)


def person(name="A", skills=("appsec",), per_week=5, **kw):
    return {"name": name, "skills": list(skills), "days_per_week": per_week, **kw}


def finding(id="F1", days=1, **kw):
    base = {"kind": "finding", "title": id, "owner": "Payments lead", "needs": ["appsec"], "arrived": "2027-01-11",
            "data": "none", "severity": "high", "exposure": "internal", "eng_days": 0}
    return base | {"id": id, "days": days} | kw


def review(id="R1", days=1, launch="2027-01-29", **kw):
    base = {"kind": "review", "title": id, "owner": "Booking lead", "needs": ["appsec"], "arrived": "2027-01-11"}
    return base | {"id": id, "days": days, "launch": launch} | kw


def project(id="P1", days=1, **kw):
    base = {"kind": "project", "title": id, "owner": "Platform lead", "needs": ["appsec"], "arrived": "2027-01-04"}
    return base | {"id": id, "days": days} | kw


def setup(people, items, weeks=2, **kw):
    return Setup(start=MON, weeks=weeks, people=people, items=items, **kw)


def answer(item, give, said="refused", weeks=1):
    return Answer(item=item, give=give, answer=said, weeks=weeks)

from datetime import date

from benchdesk.models import Engagement, Engineer, Package, Plan

MONDAY = date(2027, 1, 4)


def eng(name, lead="rating", learning="", hours=30, tz=-6, out=()):
    return Engineer(name=name, lead=lead.split(), learning=learning.split(), hours=hours, utc_offset=tz,
                    out_weeks=list(out))


def pkg(name, hours, owner=None, skill="rating", after=(), **kw):
    return Package(name=name, hours=hours, owner=owner, skill=skill, after=list(after), **kw)


def job(id, packages, due="2027-04-01", date_type="fixed", **kw):
    return Engagement(id=id, customer=id.title(), title=id, kind=kw.pop("kind", "implementation"),
                      date_type=date_type, due=date.fromisoformat(due), packages=packages, **kw)


def plan(engineers, committed=(), asks=(), **rules):
    return Plan(start=MONDAY, engineers=list(engineers), committed=list(committed), asks=list(asks), rules=rules)

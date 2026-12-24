from datetime import date

from aiquarter.models import Agreement, Portfolio, Staffing, Table, Terms, Work

START = date(2027, 1, 4)
OPEN = {"purposes": ["quality_improvement"], "train": "yes", "outside": "yes", "abroad": "yes", "link": "yes",
        "smallest_cell": 11, "ends": date(2029, 1, 1), "notice_days": 30}


def agreement(id="open", person_level=True, **terms):
    return Agreement(id=id, name=f"Agreement {id}", owner="Data owner", person_level=person_level,
                     terms=Terms(**{**OPEN, **terms}))


def work(id, value, tables=("t",), **kw):
    effort = {k: kw.pop(k) for k in ("data_engineer", "ai_engineer", "analyst", "privacy") if k in kw}
    base = {"id": id, "name": f"Work {id}", "purpose": "quality_improvement", "uses": [{"table": t} for t in tables],
            "method": "prompt", "effort": effort, "value_k": value}
    return Work(**{**base, **kw})


def portfolio(works, team=None, agreements=None, tables=None, **kw):
    team = {"data_engineer": 1, "ai_engineer": 1, "analyst": 1, "privacy": 1, **(team or {})}
    return Portfolio(start=START, team={r: Staffing(people=n) for r, n in team.items()},
                     agreements=agreements or [agreement()], tables=tables or [Table(id="t", name="T", agreements=["open"])],
                     works=works, **kw)

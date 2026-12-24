"""The invented pod: one new implementation and one migration that share the same engineers."""
from .plan import plan_from_text

TODAY = "2027-03-08"

IMPLEMENTATIONS = """id,name,promised,sow_hours,spent_hours
JUN,Juniper,2027-04-06,545,398
COB,Cobalt,2027-04-01,490,361
"""

PEOPLE = """id,name,skills,hours_per_day,off
DE1,Data engineer 1,data,6,
DE2,Data engineer 2,data,6,
APP,App engineer,app,6,
INF,Infrastructure engineer,infra,4,2027-03-15..2027-03-16
QE,Quality engineer,quality,6,
"""

FEEDS = """id,implementation,name,required,state,expected
F1,JUN,Hub case file,yes,accepted,2027-03-01
F2,JUN,Pharmacy A dispense file,yes,accepted,2027-03-03
F3,JUN,Pharmacy B dispense file,no,rejected,2027-03-18
F4,JUN,Distributor shipment file,yes,accepted,2027-03-02
F5,COB,Old platform history export,yes,accepted,2027-02-26
F6,COB,Pharmacy C dispense file,yes,accepted,2027-03-04
"""

TASKS = """id,implementation,name,skill,person,hours,after,feed,from_spec,real_data
C1,COB,Load history export,data,DE2,24,,F5,no,no
C2,COB,Map Pharmacy C dispenses,data,DE2,18,,F6,yes,no
J1,JUN,Map hub cases,data,DE1,18,,F1,yes,no
J2,JUN,Map Pharmacy A dispenses,data,DE1,12,,F2,yes,no
J3,JUN,Map Pharmacy B dispenses,data,DE1,24,,F3,yes,no
J4,JUN,Join patient journey,data,DE1,18,J1;J2;J3,F4,no,no
C3,COB,Rebuild refill risk extract,data,DE2,24,C1;C2,,no,no
C4,COB,Move alert settings,app,APP,18,,,no,no
J5,JUN,Set up alerts and dashboards,app,APP,18,J4,,no,no
J6,JUN,Environments and single sign-on,infra,INF,16,,,no,no
C5,COB,Compare old and new platform,quality,QE,24,C3;C4,,no,yes
J7,JUN,Pre-go-live data audit,quality,QE,24,J5,,no,yes
C6,COB,Monitoring and runbook,infra,INF,8,C3,,no,no
J8,JUN,Monitoring and runbook,infra,INF,8,J4;J6,,no,no
"""


def sample_plan():
    return plan_from_text(TODAY, "2027-03-26", IMPLEMENTATIONS, PEOPLE, FEEDS, TASKS)


STOCK = """ndc,opening_units,received_units
99001-0010-30,60,240
99001-0020-30,30,180
99002-0015-28,56,196
"""

_TABLET, _HIGH, _VIAL = ("99001-0010-30", 30), ("99001-0020-30", 30), ("99002-0015-28", 28)
_FILLS = [_TABLET, _VIAL, _HIGH, _TABLET, _VIAL, _TABLET, _HIGH, _VIAL, _TABLET, _HIGH, _VIAL, _TABLET,
          _HIGH, _VIAL, _TABLET, _VIAL, _HIGH, _TABLET, _VIAL, _TABLET, _HIGH, _VIAL, _TABLET, _HIGH]


def _row(n):
    ndc, units = _FILLS[n]
    return f"RX{70100 + n},pk-{(n * 37) % 90 + 10},{ndc},2027-03-0{n // 6 + 1},{units}"


def sample_file():
    """Three fills were sent twice and three others never came, so the control totals still agree."""
    right = [_row(n) for n in range(len(_FILLS))]
    wrong = list(right)
    for lost, repeated in ((16, 14), (20, 17), (23, 19)):
        wrong[lost] = right[repeated]
    wrong[7] = wrong[7].replace(wrong[7].split(",")[1], "", 1)
    head = "dispense_id,patient_key,ndc,ship_date,units"
    return {"feed": "F3", "rejected": "\n".join([head, *wrong]) + "\n", "corrected": "\n".join([head, *right]) + "\n",
            "stock": STOCK, "control_rows": len(right), "control_units": sum(u for _, u in _FILLS)}

"""Small hand-made companies for the tests. Eight weeks, the last one starting 2026-12-14."""
from datetime import date, timedelta

WEEKS = [(date(2026, 12, 14) - timedelta(weeks=7 - i)).isoformat() for i in range(8)]
WORKFLOWS = """workflow,minutes_before,minutes_with_ai,check_minutes,timed_samples
Quote comparison,60,20,10,12
Report draft,30,22,14,12
Drawing summary,20,8,6,3
"""


class Company:
    def __init__(self, workflows=WORKFLOWS):
        self.people = ["person_id,site,function,licensed,trained_on,check_score"]
        self.groups = ["site,function,data,approved_tool,access_at_work,manager_expects,champion,workshop_booked"]
        self.usage = ["week,person_id,days,workflow,runs,blocked"]
        self.workflows = workflows
        self.n = 0

    def group(self, site="Mill", function="Buying", data="open", approved="yes", access="yes", manager="yes",
              champion="yes", booked="no"):
        self.groups.append(f"{site},{function},{data},{approved},{access},{manager},{champion},{booked}")
        self.where = f"{site},{function}"
        return self

    def add(self, count, licensed="yes", score="90", weeks=(), workflow="Quote comparison", runs=1, blocked=0):
        """`weeks` are positions 0 to 7; 4 to 7 are the last four weeks."""
        for _ in range(count):
            self.n += 1
            trained = "2026-09-01" if score else ""
            self.people.append(f"P{self.n},{self.where},{licensed},{trained},{score}")
            for w in weeks:
                self.usage.append(f"{WEEKS[w]},P{self.n},2,{workflow},{runs},{blocked}")
        return self

    def files(self):
        # Rows without a day of use, so that every file spans the full eight weeks.
        span = [f"{w},P1,0,,0,0" for w in (WEEKS[0], WEEKS[7])]
        return {"people": "\n".join(self.people), "groups": "\n".join(self.groups),
                "usage": "\n".join(self.usage + span), "workflows": self.workflows}


ALWAYS = tuple(range(8))
LAPSED = (0, 1)

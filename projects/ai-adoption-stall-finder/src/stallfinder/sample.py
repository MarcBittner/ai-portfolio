"""An invented manufacturer with four sites. Built from fixed counts, so every figure on screen can be checked here."""
from datetime import date, timedelta
from functools import cache

LATEST = date(2026, 12, 14)
WEEKS = 12

WORKFLOWS = """workflow,minutes_before,minutes_with_ai,check_minutes,timed_samples
Supplier invoice reply,18,6,3,24
Supplier quote comparison,55,20,10,14
Inspection report draft,30,22,14,12
Service report tidy-up,25,10,5,8
Drawing note summary,20,8,6,3
Customer reply draft,12,5,3,30
Shift handover note,15,6,3,6
Schedule change notice,20,8,4,9
"""

# site, function, data, approved, access, manager, champion, booked,
#   people, licensed, attended, passed,
#   habit among passed, habit among the rest, habit four weeks earlier, others who tried it,
#   workflow, of the others how many used it for that task, runs a week, people blocked
GROUPS = [
    ("Eastmere", "Engineering", "controlled", "no", "yes", "yes", "no", "yes",
     62, 58, 50, 44, 7, 2, 10, 32, "Drawing note summary", 12, 2, 14),
    ("Northgate", "Shop floor", "open", "yes", "no", "yes", "no", "no",
     84, 31, 20, 12, 5, 1, 6, 8, "Shift handover note", 4, 3, 0),
    ("Pier Nine", "Field service", "open", "yes", "yes", "yes", "yes", "yes",
     48, 46, 44, 40, 9, 2, 12, 32, "Service report tidy-up", 0, 3, 0),
    ("Harlow", "Quality", "open", "yes", "yes", "no", "yes", "no",
     26, 26, 25, 22, 6, 1, 12, 15, "Inspection report draft", 9, 4, 0),
    ("Northgate", "Purchasing", "open", "yes", "yes", "yes", "yes", "yes",
     34, 32, 12, 9, 7, 1, 7, 14, "Supplier quote comparison", 6, 2, 0),
    ("Harlow", "Planning", "open", "yes", "yes", "no", "yes", "yes",
     22, 21, 11, 8, 3, 5, 8, 10, "Schedule change notice", 5, 3, 0),
    ("Northgate", "Engineering", "open", "yes", "yes", "yes", "yes", "no",
     38, 36, 33, 30, 9, 2, 10, 16, "Drawing note summary", 6, 2, 9),
    ("Head Office", "Finance", "open", "yes", "yes", "yes", "yes", "no",
     30, 30, 29, 27, 20, 1, 19, 6, "Supplier invoice reply", 3, 8, 0),
    ("Eastmere", "Purchasing", "open", "yes", "yes", "yes", "yes", "no",
     18, 18, 17, 15, 11, 1, 11, 4, "Supplier quote comparison", 2, 3, 0),
    ("Head Office", "Customer support", "open", "yes", "yes", "yes", "yes", "no",
     40, 38, 34, 30, 13, 1, 8, 12, "Customer reply draft", 6, 12, 0),
    ("Pier Nine", "Finance", "open", "yes", "yes", "yes", "no", "no",
     4, 4, 3, 3, 1, 0, 1, 1, "Supplier invoice reply", 0, 3, 0),
]


@cache
def files() -> dict[str, str]:
    people = ["person_id,site,function,licensed,trained_on,check_score"]
    groups = ["site,function,data,approved_tool,access_at_work,manager_expects,champion,workshop_booked"]
    usage = ["week,person_id,days,workflow,runs,blocked"]
    monday = [(LATEST - timedelta(weeks=WEEKS - 1 - i)).isoformat() for i in range(WEEKS)]
    number = 1000
    for (site, function, data, approved, access, manager, champion, booked, count, licensed, attended, passed,
         habit_passed, habit_rest, before, tried, workflow, on_task, runs, blocked) in GROUPS:
        groups.append(f"{site},{function},{data},{approved},{access},{manager},{champion},{booked}")
        steady = [*range(habit_passed), *range(passed, passed + habit_rest)]
        others = [i for i in range(licensed) if i not in steady][:tried]
        order = steady + others
        for i in range(count):
            number += 1
            trained = (date(2026, 8, 31) + timedelta(days=i % 40)).isoformat() if i < attended else ""
            score = 72 + i * 7 % 27 if i < passed else 41 + i * 5 % 27 if i < attended else ""
            people.append(f"E{number},{site},{function},{'yes' if i < licensed else 'no'},{trained},{score}")
            if i not in order:
                continue
            place = order.index(i)
            active = {0, 1, 2} if place % 2 else {1, 3}
            if place < before:
                active |= {4, 5, 6, 7}
            elif place % 3 == 0:
                active |= {5}
            if i in steady:
                active |= {8, 9, 10, 11} if place % 3 else {8, 10, 11}
            elif place % 4 == 0 or place < blocked:
                active |= {9}
            tagged = i in steady or place - len(steady) < on_task
            for w in sorted(active):
                stops = 2 if place < blocked and w == max(active) else 0
                usage.append(f"{monday[w]},E{number},{2 + (place + w) % 3 if i in steady else 1},"
                             f"{workflow if tagged and w >= 4 else ''},{runs if i in steady else 1},{stops}")
    return {"people": "\n".join(people) + "\n", "groups": "\n".join(groups) + "\n",
            "usage": "\n".join(usage) + "\n", "workflows": WORKFLOWS}

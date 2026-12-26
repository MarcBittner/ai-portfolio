"""The invented matter that the page opens with."""
from pathlib import Path

HERE = Path(__file__).parent / "sample"
DATES = {
    "VisitScorer.java": "2019-04-11", "RouteBuilder.java": "2019-06-03", "TravelCache.java": "1-22 2018-09-20; 23-27 2020-02-06; "
    "28-39 2018-09-20", "AlarmQueue.java": "2018-10-02", "BusReader.java": "2018-11-19", "Overtime.java": "2020-01-14",
    "Distance.java": "2021-09-02", "SiteRecord.java": "2018-09-04",
    "JobRanker.java": "2022-07-18", "TourPlanner.java": "2022-08-09", "RoadCache.java": "2022-07-05",
    "EventQueue.java": "2022-07-05", "LiftBus.java": "2022-09-12", "PayRules.java": "2022-10-03",
    "GeoFallback.java": "2020-05-18", "Customer.java": "2022-06-27", "PartsOrder.java": "2022-11-08",
}
PUBLIC = {
    "RingQueue.java": ("open source", "Opentide queue 2.3, MIT licence, published 2015-08-21"),
    "TimedCache.java": ("open source", "Opentide cache 1.4, MIT licence, published 2016-03-07"),
    "StatusFrame.java": ("published standard", "Lift status bus standard, annex B, published 2014-05-30"),
}
ENTRIES = [
    ("Ranks open repair visits: waiting time raises the score, travel lowers it, a trapped person goes first.",
     "VisitScorer.java", (1, 52), "JobRanker.java", (1, 39), "copied"),
    ("Adds up overtime: double at night, two and a half times on public holidays, one and a third otherwise.",
     "Overtime.java", (6, 19), "PayRules.java", (8, 21), "copied"),
    ("Estimates road distance from map points when the map service is down.",
     "Distance.java", (5, 14), "GeoFallback.java", (7, 16), "copied"),
    ("Holds alarms in a fixed-size queue until a dispatcher takes them.",
     "AlarmQueue.java", (4, 36), "EventQueue.java", (4, 36), "copied"),
    ("Reads the status message that a lift sends over its bus.",
     "BusReader.java", (7, 20), "LiftBus.java", (13, 26), "copied"),
    ("Stores a name, an address and a count for one record.",
     "SiteRecord.java", (4, 28), "Customer.java", (4, 28), "copied"),
    ("Keeps travel times for a while. In the rush hour they expire sooner.",
     "TravelCache.java", (7, 39), "RoadCache.java", (7, 38), "public"),
]


def files(side):
    return [{"name": p.name, "text": p.read_text(), "dates": DATES.get(p.name, "")} for p in sorted((HERE / side).glob("*.java"))]


def matter():
    return {
        "language": "java", "access": "2022-03-14", "min_run": 25, "marks_needed": 2, "whose": "ours",
        "ours": files("ours"), "theirs": files("theirs"),
        "public": [f | {"kind": PUBLIC[f["name"]][0], "source": PUBLIC[f["name"]][1], "on": True} for f in files("public")],
        "entries": [{"id": str(n), "what": what, "ours": {"file": a, "lines": list(la)}, "theirs": {"file": b, "lines": list(lb)},
                     "call": call, "reason": ""} for n, (what, a, la, b, lb, call) in enumerate(ENTRIES, 1)],
    }

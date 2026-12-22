"""The team's next two weeks: requests from four departments against what four people can do."""

from .platform import Conflict

# (id, skill, capacity days, growth goal)
PEOPLE = [
    ("Data engineer A (senior)", "data", 8, "streaming"),
    ("Data engineer B", "data", 9, "warehouse"),
    ("Applied scientist A (senior)", "science", 8, "ranking"),
    ("Applied scientist B", "science", 9, "production"),
]
# days of on-call a person loses; the rotation is monthly, so it falls on one person per sprint
ON_CALL = ("Data engineer A (senior)", 2)

REQUESTS = [
    {"id": "churn", "from": "Marketing", "title": "Churn score for renewal emails", "skill": "science", "days": 6,
     "tag": "production", "value": "Renewal campaign starts in 3 weeks", "member_location": False,
     "if_late": "the campaign goes to everyone instead of those likely to leave"},
    {"id": "revenue", "from": "Finance", "title": "Subscription revenue model for month close", "skill": "data",
     "days": 7, "tag": "warehouse", "value": "Close is done by hand today", "member_location": False,
     "if_late": "finance closes the month by hand again"},
    {"id": "heat", "from": "Product", "title": "Popular-route heatmap from recorded hikes", "skill": "data",
     "days": 6, "tag": "streaming", "value": "Named in the spring roadmap", "member_location": True,
     "if_late": "the map feature moves to the next release"},
    {"id": "selfserve", "from": "Data analytics", "title": "Documented trail tables analysts can query alone",
     "skill": "data", "days": 5, "tag": "warehouse", "value": "Removes about 4 requests a week",
     "member_location": False, "if_late": "analysts keep filing one-off requests"},
    {"id": "similar", "from": "Product", "title": "Similar-trails ranking on the trail page", "skill": "science",
     "days": 8, "tag": "ranking", "value": "Test planned this quarter", "member_location": False,
     "if_late": "the test starts a sprint later"},
]
FIX_MODEL = {"id": "snow", "from": "On-call", "title": "Retrain the trail ranker for snow and release it",
             "skill": "science", "days": 4, "tag": "production", "value": "Members are being sent to snowed-in trails",
             "member_location": False, "if_late": "hit rate stays low and members see closed trails"}
FIX_DATA = {"id": "units", "from": "On-call", "title": "Fix the app release that sends kilometres", "skill": "data",
            "days": 2, "tag": "streaming", "value": "A week of events is on hold", "member_location": False,
            "if_late": "monitoring and training run on last week's data"}


class Plan:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.order = [r["id"] for r in REQUESTS]
        self.reviewed: set[str] = set()

    def move_up(self, request: str) -> None:
        if request not in self.order:
            raise Conflict("Only department requests can be moved; incidents stay on top.")
        i = self.order.index(request)
        if i:
            self.order[i - 1], self.order[i] = self.order[i], self.order[i - 1]

    def approve_privacy(self, request: str) -> None:
        if not any(r["id"] == request and r["member_location"] for r in REQUESTS):
            raise Conflict("That request does not use member location.")
        self.reviewed.add(request)

    def build(self, desk: dict) -> dict:
        incidents = ([FIX_MODEL] if desk["monitor"]["needs_release"] else []) + ([FIX_DATA] if desk["held"] else [])
        by_id = {r["id"]: r for r in REQUESTS}
        left = {p[0]: p[2] - (ON_CALL[1] if p[0] == ON_CALL[0] else 0) for p in PEOPLE}
        items = []
        for r in incidents + [by_id[i] for i in self.order]:
            row = {**r, "owner": None, "stretch": False, "movable": r["id"] in by_id,
                   "needs_review": r["member_location"] and r["id"] not in self.reviewed}
            able = [p for p in PEOPLE if p[1] == r["skill"] and left[p[0]] >= r["days"]]
            if row["needs_review"]:
                row["status"] = "Waiting for privacy review"
            elif able:
                # someone whose growth goal this serves gets it first, then whoever has most room
                who = max(able, key=lambda p: (p[3] == r["tag"], left[p[0]]))
                left[who[0]] -= r["days"]
                row.update(owner=who[0], stretch=who[3] == r["tag"], status="This sprint")
            else:
                row["status"] = "Slips to next sprint"
            items.append(row)
        people = [{"name": n, "capacity": c - (ON_CALL[1] if n == ON_CALL[0] else 0), "free": left[n], "goal": g,
                   "on_call": n == ON_CALL[0], "growing": any(i["owner"] == n and i["stretch"] for i in items)}
                  for n, _, c, g in PEOPLE]
        return {"items": items, "people": people, "update": update(desk, items, people)}


def update(desk: dict, items: list[dict], people: list[dict]) -> str:
    m, latest = desk["monitor"], desk["monitor"]["latest"]
    lines = [f"Data and ML update, week of {desk['week']}", "",
             (f"Trail recommender: {latest['hit_rate']:.0%} of top picks were hiked "
              f"(autumn baseline {m['baseline']:.0%}). Model v{desk['production']} is live.")]
    if m["needs_release"]:
        lines.append("Risk: snow has changed what members hike and the live model has not learned it.")
    if desk["held"]:
        lines.append(f"Risk: the week of {desk['held']['week']} is on hold after a failed data test.")
    for title, status in (("In this sprint", "This sprint"), ("Slipping", "Slips to next sprint"),
                          ("Blocked on privacy review", "Waiting for privacy review")):
        picked = [i for i in items if i["status"] == status]
        if not picked:
            continue
        lines += ["", f"{title}:"]
        for i in picked:
            tail = f" If it waits: {i['if_late']}." if status != "This sprint" else ""
            lines.append(f"- {i['from']}: {i['title']} ({i['days']} days).{tail}")
    spare = [f"{p['name']}: {p['free']} day{'s' if p['free'] > 1 else ''}" for p in people if p["free"]]
    if spare:
        lines += ["", "Unbooked: " + ", ".join(spare) + "."]
    return "\n".join(lines)

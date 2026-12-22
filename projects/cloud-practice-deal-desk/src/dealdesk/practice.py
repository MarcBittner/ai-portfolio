"""Offerings, architects and opportunities of an invented cloud services practice, and the rules between them."""
import copy

from .review import review
from .terraform import reference

OFFERINGS = {
    "landing-zone": {"name": "Cloud landing zone", "weeks": 8, "price": 96000,
                     "roles": [["Hybrid cloud", 24], ["Infrastructure-as-Code", 16], ["Security", 8]]},
    "containers": {"name": "Container platform", "weeks": 12, "price": 168000,
                   "roles": [["Kubernetes", 24], ["SRE", 12], ["Security", 8]]},
    "iac-cicd": {"name": "Infrastructure-as-Code and CI/CD with security checks", "weeks": 10, "price": 120000,
                 "roles": [["CI/CD", 20], ["Infrastructure-as-Code", 16], ["Security", 8]]},
    "migration": {"name": "Hybrid cloud migration", "weeks": 16, "price": 240000,
                  "roles": [["Hybrid cloud", 24], ["VMware", 16], ["SRE", 8]]},
}

# name, skills, weekly hours available for client work, hours already committed
ARCHITECTS = [
    ["Priya Raman", ["Hybrid cloud", "Infrastructure-as-Code"], 36, 12],
    ["Marcus Lee", ["Kubernetes", "CI/CD"], 36, 8],
    ["Elena Petrova", ["Security", "Infrastructure-as-Code"], 32, 14],
    ["Diego Alvarez", ["SRE", "Kubernetes"], 36, 20],
    ["Hannah Okafor", ["CI/CD", "Security"], 32, 12],
    ["Tom Becker", ["VMware", "Hybrid cloud"], 36, 30],
]

STAGES = {"Discovery": 0.2, "Scoping": 0.4, "Proposal sent": 0.6, "Won": 1.0, "Lost": 0.0}


def _weak_landing_zone() -> str:
    return (reference("landing-zone", "northwind")
            .replace("storage_encrypted           = true", "storage_encrypted           = false")
            .replace("multi_az                    = true", "multi_az                    = false")
            .replace("from_port   = 443\n    to_port     = 443", "from_port   = 22\n    to_port     = 22"))


def _weak_containers() -> str:
    return (reference("containers", "bluepeak").replace("min_size     = 2", "min_size     = 1")
            .replace('["m6i.large"]', '["m6i.8xlarge"]'))


def _opportunity(key, client, offering, stage, need, design):
    return {"id": key, "client": client, "offering": offering, "stage": stage, "need": need, "design": design,
            "team": {}, "summary": None}


def seed() -> list[dict]:
    return [
        _opportunity("northwind", "Northwind Freight", "landing-zone", "Scoping",
                     "Move from one shared account to a governed AWS foundation before an audit.",
                     _weak_landing_zone()),
        _opportunity("bluepeak", "Bluepeak Health", "containers", "Scoping",
                     "Run twelve services on Kubernetes with an on-call rotation.", _weak_containers()),
        _opportunity("harbor", "Harbor Mutual", "migration", "Discovery",
                     "Leave a VMware data center when the lease ends next year.",
                     reference("migration", "harbor")),
        _opportunity("cobalt", "Cobalt Retail", "iac-cicd", "Proposal sent",
                     "Release weekly instead of quarterly, with security checks in the pipeline.",
                     reference("iac-cicd", "cobalt")),
        _opportunity("juniper", "Juniper Schools", "landing-zone", "Won", "Landing zone for student systems.",
                     reference("landing-zone", "juniper")),
        _opportunity("ridgeway", "Ridgeway Foods", "containers", "Lost", "Platform for plant software.",
                     reference("containers", "ridgeway")),
    ]


class Practice:
    def __init__(self) -> None:
        self.opportunities = {o["id"]: o for o in copy.deepcopy(seed())}

    def booked(self, name: str) -> int:
        fixed = next(a[3] for a in ARCHITECTS if a[0] == name)
        return fixed + sum(hours for o in self.opportunities.values() if o["stage"] != "Lost"
                           for skill, hours in OFFERINGS[o["offering"]]["roles"] if o["team"].get(skill) == name)

    def candidates(self, skill: str, hours: int) -> list[dict]:
        out = [{"name": name, "free": cap - self.booked(name)} for name, skills, cap, _ in ARCHITECTS
               if skill in skills]
        for c in out:
            c["fits"] = c["free"] >= hours
        return sorted(out, key=lambda c: -c["free"])

    def assign(self, key: str, skill: str, name: str) -> None:
        opp = self.open(key)
        offering = OFFERINGS[opp["offering"]]
        hours = dict(offering["roles"]).get(skill)
        if hours is None:
            raise ValueError(f"{offering['name']} has no {skill} role")
        if not name:
            opp["team"].pop(skill, None)
            return
        match = next((c for c in self.candidates(skill, hours) if c["name"] == name), None)
        if not match:
            raise ValueError(f"{name} does not list {skill}")
        if opp["team"].get(skill) != name and not match["fits"]:
            raise ValueError(f"{name} has {match['free']} free hours a week; this role needs {hours}")
        opp["team"][skill] = name

    def open(self, key: str) -> dict:
        opp = self.opportunities[key]
        if opp["stage"] not in ("Discovery", "Scoping"):
            raise ValueError(f"{opp['client']} is at {opp['stage']}; it can no longer be changed")
        return opp

    def set_design(self, key: str, design: str) -> None:
        opp = self.open(key)
        opp["design"], opp["summary"] = design, None

    def blockers(self, opp: dict) -> list[str]:
        out = []
        errors = sum(f["severity"] == "blocker" for f in review(opp["design"]))
        if errors:
            out.append(f"{errors} design review blocker{'s' if errors > 1 else ''} open")
        missing = [skill for skill, _ in OFFERINGS[opp["offering"]]["roles"] if skill not in opp["team"]]
        if missing:
            out.append(f"No architect assigned for {', '.join(missing)}")
        return out

    def send(self, key: str) -> None:
        opp = self.open(key)
        if reasons := self.blockers(opp):
            raise ValueError("Not ready to send: " + "; ".join(reasons))
        opp["stage"] = "Proposal sent"

    def detail(self, key: str) -> dict:
        opp = self.opportunities[key]
        offering = OFFERINGS[opp["offering"]]
        editable = opp["stage"] in ("Discovery", "Scoping")
        roles = [{"skill": skill, "hours": hours, "assigned": opp["team"].get(skill),
                  "candidates": self.candidates(skill, hours)} for skill, hours in offering["roles"]]
        return opp | {"offeringName": offering["name"], "weeks": offering["weeks"], "price": offering["price"],
                      "findings": review(opp["design"]), "roles": roles, "editable": editable,
                      "notReady": self.blockers(opp) if editable else []}

    def board(self) -> dict:
        rows, gaps = [], []
        for opp in self.opportunities.values():
            offering = OFFERINGS[opp["offering"]]
            live = opp["stage"] in ("Discovery", "Scoping")
            rows.append({"id": opp["id"], "client": opp["client"], "offering": offering["name"],
                         "stage": opp["stage"], "price": offering["price"],
                         "blockers": sum(f["severity"] == "blocker" for f in review(opp["design"])),
                         "staffed": f"{len(opp['team'])}/{len(offering['roles'])}" if live else "-"})
            for skill, hours in offering["roles"] if live else []:
                if skill not in opp["team"] and not any(c["fits"] for c in self.candidates(skill, hours)):
                    gaps.append({"client": opp["client"], "skill": skill, "hours": hours})
        team = [{"name": name, "skills": skills, "capacity": cap, "booked": self.booked(name),
                 "utilization": round(100 * self.booked(name) / cap)} for name, skills, cap, _ in ARCHITECTS]
        won = sum(r["stage"] == "Won" for r in rows)
        closed = won + sum(r["stage"] == "Lost" for r in rows)
        return {"opportunities": rows, "team": team, "gaps": gaps, "metrics": {
            "openPipeline": sum(r["price"] for r in rows if r["stage"] not in ("Won", "Lost")),
            "weightedPipeline": round(sum(r["price"] * STAGES[r["stage"]] for r in rows
                                          if r["stage"] not in ("Won", "Lost"))),
            "winRate": round(100 * won / closed) if closed else 0,
            "utilization": round(100 * sum(t["booked"] for t in team) / sum(t["capacity"] for t in team))}}

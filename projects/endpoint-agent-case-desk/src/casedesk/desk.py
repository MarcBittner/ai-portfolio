"""The case queue: what is overdue, what repeats across partners, and what may be closed."""
import copy

from .data import CASES
from .diagnose import diagnose

UPDATE_EVERY_H = {"urgent": 2, "high": 8, "normal": 24}
TREND_PARTNERS = 3


class Refused(Exception):
    pass


class Desk:
    def __init__(self):
        self.cases = {}
        for c in copy.deepcopy(CASES):
            self.cases[c["id"]] = c | {"status": "open", "diagnosis": None, "notes": [], "result": ""}
        self.articles: list[dict] = []
        self.defects: dict[str, dict] = {}

    def get(self, cid: str) -> dict:
        if cid not in self.cases:
            raise KeyError(cid)
        return self.cases[cid]

    def flags(self, c: dict) -> list[str]:
        if c["status"] == "resolved":
            return []
        out = []
        if c["updated_h"] > UPDATE_EVERY_H[c["priority"]]:
            out.append(f"No partner update for {c['updated_h']} h")
        if c["priority"] == "urgent" and c["status"] == "open":
            out.append("Urgent, not escalated")
        if not c["diagnosis"]:
            out.append("No findings written")
        return out

    def trends(self) -> list[dict]:
        groups: dict[str, list[dict]] = {}
        for c in self.cases.values():
            for f in diagnose(c["log"])["findings"]:
                groups.setdefault(f["id"], []).append({"case": c["id"], "partner": c["partner"], "title": f["title"],
                                                       "defect": f["defect"]})
        out = []
        for rule, hits in groups.items():
            partners = sorted({h["partner"] for h in hits})
            if len(partners) >= TREND_PARTNERS:
                out.append({"rule": rule, "title": hits[0]["title"], "partners": partners, "defect": hits[0]["defect"],
                            "cases": [h["case"] for h in hits], "reported": rule in self.defects})
        return out

    def queue(self) -> dict:
        rank = {"urgent": 0, "high": 1, "normal": 2}
        rows = [{k: c[k] for k in ("id", "partner", "device", "subject", "priority", "owner", "status", "opened_h")}
                | {"flags": self.flags(c)} for c in self.cases.values()]
        rows.sort(key=lambda r: (r["status"] == "resolved", rank[r["priority"]], -r["opened_h"]))
        return {"cases": rows, "trends": self.trends(), "articles": self.articles,
                "review": {o: sum(1 for r in rows if r["owner"] == o and r["flags"]) for o in ("Junior A", "Junior B")}}

    def view(self, cid: str) -> dict:
        c = self.get(cid)
        rules = {f["id"] for f in (c["diagnosis"] or {}).get("findings", [])}
        return c | {"flags": self.flags(c), "known": [a for a in self.articles if a["rule"] in rules],
                    "defects": [d for r, d in self.defects.items() if r in rules]}

    def run_diagnosis(self, cid: str) -> dict:
        c = self.get(cid)
        c["diagnosis"] = diagnose(c["log"])
        found = c["diagnosis"]["findings"]
        note = "; ".join(f["title"] for f in found) if found else "No known fault matched. More evidence needed."
        c["notes"].append(f"Diagnosis: {note}")
        return self.view(cid)

    def escalate(self, cid: str, to: str) -> dict:
        c = self.get(cid)
        if c["status"] == "resolved":
            raise Refused("This case is resolved.")
        if not c["diagnosis"]:
            raise Refused("Run the diagnosis first, so the next person gets findings and evidence.")
        if to == "development":
            found = next((f for f in c["diagnosis"]["findings"] if f["defect"]), None)
            if not found:
                raise Refused("Nothing here points to a product fault. Escalate to a senior instead.")
            self.defects[found["id"]] = self.defect_report(found)
            c["notes"].append("Escalated to development with a defect report")
        else:
            c["notes"].append("Escalated to a senior technician with findings")
        c["status"] = "escalated"
        return self.view(cid)

    def defect_report(self, finding: dict) -> dict:
        hits = [(c, f) for c in self.cases.values() for f in diagnose(c["log"])["findings"] if f["id"] == finding["id"]]
        partners = sorted({c["partner"] for c, _ in hits})
        text = [f"Suspected defect: {finding['title']}",
                f"Affected: {len(partners)} partners, {len(hits)} cases ({', '.join(c['id'] for c, _ in hits)})",
                f"Why it looks like the product: {finding['cause']}",
                "Partner impact: the device is unmanaged until the old service is started by hand.",
                "Workaround: " + " ".join(f"{s}." for s in finding["fix"]),
                "Evidence:"]
        text += [f"  {c['id']} {c['device']}: {e['text']}" for c, f in hits for e in f["evidence"]]
        return {"rule": finding["id"], "text": "\n".join(text)}

    def resolve(self, cid: str, result: str) -> dict:
        c = self.get(cid)
        result = " ".join(result.split())
        if not (c["diagnosis"] and c["diagnosis"]["findings"]):
            raise Refused("A case cannot close without findings that name a cause.")
        if len(result) < 20:
            raise Refused("Write what was done and how it was checked (at least 20 characters).")
        c["status"], c["result"] = "resolved", result
        c["notes"].append(f"Resolved: {result}")
        return self.view(cid)

    def article(self, cid: str) -> dict:
        c = self.get(cid)
        if c["status"] != "resolved":
            raise Refused("Resolve the case first. An article records a fix that worked.")
        f = c["diagnosis"]["findings"][0]
        art = {"rule": f["id"], "title": f["title"], "from_case": cid,
               "body": "\n".join([f"Symptom: {c['subject']}", f"Cause: {f['cause']}", "Checks (read only):",
                                  *[f"  {s}" for s in f["checks"]], "Fix:",
                                  *[f"  {i}. {s}" for i, s in enumerate(f["fix"], 1)],
                                  f"Confirmed by: {c['result']}"])}
        self.articles = [a for a in self.articles if a["rule"] != f["id"]] + [art]
        return art

import json
from datetime import date, timedelta

from .answer import retrieve, sentences
from .audit import Audit
from .corpus import DATA
from .retrieval import Index

LAUNCHES = json.loads((DATA / "launches.json").read_text())
REQUIREMENTS = json.loads((DATA / "requirements.json").read_text())


def meets(rule: str, value) -> bool:
    if rule == "is_true":
        return value is True
    if rule == "is_false":
        return value is False
    if rule == "not_guaranteed":
        return "guaranteed" not in str(value).lower() and "risk free" not in str(value).lower()
    if rule.startswith("max:"):
        return value <= float(rule[4:])
    raise ValueError(rule)


class Desk:
    def __init__(self, index: Index):
        self.index = index
        self.audit = Audit()
        self.items: dict[str, dict] = {}
        self.signed: dict[str, str] = {}
        launches = {x["id"]: x for x in LAUNCHES}
        for req in REQUIREMENTS:
            launch = launches[req["launch"]]
            fact = next(f for f in launch["facts"] if f["key"] == req["fact"])
            hits, trace, found = retrieve(index, req["query"], "full")
            top = hits[0]["id"] if found else None
            gap = not meets(req["rule"], fact["value"])
            due = date.fromisoformat(launch["target"]) - timedelta(days=14)
            self.items[req["id"]] = {
                "id": req["id"],
                "launch": req["launch"],
                "title": req["title"],
                "section": top,
                "passage": " ".join(sentences(index.by_id[top].text)) if top else "",
                "trace": trace,
                "launch_says": fact["text"],
                "finding": "needs a person" if not found else "gap" if gap else "met",
                "owner": req["owner"],
                "action": req["action"] if gap else "",
                "due": due.isoformat() if gap else "",
                "action_status": "open" if gap else "",
                "evidence": "",
                "review": "",
            }

    def launches(self) -> list[dict]:
        out = []
        for launch in LAUNCHES:
            items = [i for i in self.items.values() if i["launch"] == launch["id"]]
            open_actions = sum(i["action_status"] == "open" for i in items)
            unreviewed = sum(not i["review"] for i in items)
            out.append(
                {
                    **{k: launch[k] for k in ("id", "name", "target", "markets", "summary")},
                    "items": items,
                    "open_actions": open_actions,
                    "unreviewed": unreviewed,
                    "signed_by": self.signed.get(launch["id"], ""),
                    "ready": not open_actions and not unreviewed,
                }
            )
        return out

    def review(self, item_id: str, decision: str, reviewer: str, note: str) -> dict:
        item = self.items[item_id]
        if decision == "reject" and not note.strip():
            raise ValueError("Say why you disagree with the finding.")
        if decision == "accept":
            item["review"] = f"accepted by {reviewer}"
        else:
            flipped = "met" if item["finding"] == "gap" else "gap"
            item.update(
                finding=flipped,
                review=f"overridden by {reviewer}: {note.strip()}",
                action_status="open" if flipped == "gap" else "",
                action=(item["action"] or "Agree the fix with Compliance.") if flipped == "gap" else "",
            )
        self.audit.add(reviewer, f"{decision} finding", item_id, note.strip())
        return item

    def close(self, item_id: str, reviewer: str, evidence: str) -> dict:
        item = self.items[item_id]
        if item["action_status"] != "open":
            raise ValueError("There is no open action on this requirement.")
        if len(evidence.strip()) < 10:
            raise ValueError("Write what was done, at least 10 characters, before closing an action.")
        item.update(action_status="done", evidence=evidence.strip())
        self.audit.add(reviewer, "closed action", item_id, evidence.strip())
        return item

    def sign(self, launch_id: str, reviewer: str) -> None:
        launch = next(x for x in self.launches() if x["id"] == launch_id)
        if not launch["ready"]:
            self.audit.add(reviewer, "sign-off refused", launch_id, "")
            raise ValueError(
                f"Cannot sign off: {launch['open_actions']} open actions and {launch['unreviewed']} unreviewed findings."
            )
        self.signed[launch_id] = reviewer
        self.audit.add(reviewer, "signed off launch", launch_id, "")

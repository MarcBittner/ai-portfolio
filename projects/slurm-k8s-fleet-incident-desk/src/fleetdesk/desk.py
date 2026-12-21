import copy

from fleetdesk import triage
from fleetdesk.fleet import JOBS, Node, build_nodes
from fleetdesk.incidents import INCIDENTS

MAX_UNAVAILABLE = 0.25
OK_STATE = {"slurm": "idle", "k8s": "Ready"}
DOWN_STATE = {"slurm": "drain", "k8s": "cordoned"}


class Refused(Exception):
    pass


class Desk:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.nodes: list[Node] = build_nodes()
        self.incidents = copy.deepcopy(INCIDENTS)
        self.done: dict[str, list[str]] = {i["id"]: [] for i in self.incidents}
        self.log: list[dict] = []

    def node(self, nid: str) -> Node:
        return next(n for n in self.nodes if n.id == nid)

    def incident(self, iid: str) -> dict:
        for i in self.incidents:
            if i["id"] == iid:
                return i
        raise KeyError(iid)

    def partition_view(self) -> list[dict]:
        out = []
        for part in sorted({n.partition for n in self.nodes}):
            ns = [n for n in self.nodes if n.partition == part]
            down = [n.id for n in ns if n.unavailable]
            out.append({"partition": part, "scheduler": ns[0].scheduler, "nodes": len(ns), "unavailable": down,
                        "unavailable_pct": round(100 * len(down) / len(ns), 1), "gpus": sum(n.gpus for n in ns)})
        return out

    def top(self, iid: str) -> dict:
        return triage.rank(self.incident(iid)["signals"])[0]

    def plan(self, iid: str) -> list[dict]:
        top = self.top(iid)
        steps = triage.hypothesis(top["id"])["plan"]
        return [{**s, "done": s["id"] in self.done[iid]} for s in steps]

    def status(self, iid: str) -> str:
        steps = self.plan(iid)
        if steps and all(s["done"] for s in steps):
            return "resolved"
        return "mitigating" if any(s["done"] for s in steps) else "open"

    def unavailable_after(self, step: dict, inc: dict) -> tuple[str, float]:
        part = inc["affects"]["partition"]
        ns = [n for n in self.nodes if n.partition == part]
        targets = set(inc["affects"]["nodes"])
        down = {n.id for n in ns if n.unavailable} | targets
        return part, len(down) / len(ns)

    def apply(self, iid: str, step_id: str) -> dict:
        inc = self.incident(iid)
        step = next((s for s in self.plan(iid) if s["id"] == step_id), None)
        if step is None:
            raise KeyError(step_id)
        if step["done"]:
            raise Refused("step already applied")
        for need in step.get("needs", []):
            if need not in self.done[iid]:
                raise Refused(f"step '{need}' must be applied first")
        if step.get("drain"):
            part, frac = self.unavailable_after(step, inc)
            if frac > MAX_UNAVAILABLE:
                blockers = [n.id for n in self.nodes if n.partition == part and n.unavailable and n.id not in inc["affects"]["nodes"]]
                raise Refused(
                    f"{part} would have {round(frac * 100)}% of nodes out of service (limit {round(MAX_UNAVAILABLE * 100)}%). "
                    f"Already out: {', '.join(blockers) or 'none'}. Return those first."
                )
        if step.get("job") and JOBS[step["job"]]["checkpoint_min"] > 30:
            raise Refused("last checkpoint is too old to requeue safely")
        for nid in step.get("nodes", inc["affects"]["nodes"]):
            n = self.node(nid)
            if step.get("drain"):
                n.state, n.reason = DOWN_STATE[n.scheduler], inc["title"]
            elif step.get("restore"):
                n.state, n.reason = OK_STATE[n.scheduler], ""
            if step.get("job"):
                n.jobs = [j for j in n.jobs if j != step["job"]]
        self.done[iid].append(step_id)
        entry = {"incident": iid, "step": step_id, "cmd": step["cmd"], "simulated": True}
        self.log.append(entry)
        return entry

    def customer_note(self, iid: str) -> dict:
        inc = self.incident(iid)
        top = self.top(iid)
        status = self.status(iid)
        sure = top["score"] >= 0.6
        cause = (top["explain"] if sure else "We are still confirming the cause and will say so as soon as we know.")
        action = {
            "open": "Our engineers are working on it now.",
            "mitigating": "A fix is in progress and part of it is already applied.",
            "resolved": "The fix is applied and service is back to normal.",
        }[status]
        who = inc["affects"]["customer"]
        text = (
            f"Subject: {inc['title']} ({status})\n\n"
            f"Hello,\n\n"
            f"What you may have noticed: {inc['report']}\n"
            f"Who is affected: {who}, service {inc['affects']['service']}.\n"
            f"What happened: {cause}\n"
            f"What we are doing: {action}\n"
            f"Your data: no data was lost or exposed by this issue.\n"
            f"Next update: within 60 minutes, or sooner once resolved.\n\n"
            f"Fleet reliability team"
        )
        return {"incident": iid, "status": status, "confident": sure, "text": text}


DESK = Desk()

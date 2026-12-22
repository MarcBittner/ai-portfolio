import hashlib
import json

from . import mdm, policy
from .data import PEOPLE, SITES

QA_APPROVERS = ("Elena, quality assurance", "Tom, IT change owner")
AUTHOR = "Tom, IT change owner"


class Refused(Exception):
    pass


class Workspace:
    def __init__(self) -> None:
        self.golden: set[str] = set()
        self.live = {g: list(t) for g, t in policy.BASELINE.items()}
        self.tested: dict[str, dict] = {}
        self.released: list[dict] = []
        self.audit: list[dict] = []

    def log(self, actor: str, action: str, detail: str) -> None:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 12
        body = {"n": len(self.audit) + 1, "actor": actor, "action": action, "detail": detail, "prev": prev}
        digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
        self.audit.append(body | {"hash": digest})

    def approve_merge(self, key: str) -> None:
        group = next((g for g in mdm.match() if g["key"] == key), None)
        if group is None:
            raise Refused(f"No match group {key}")
        if key not in self.golden:
            self.golden.add(key)
            self.log("Data steward", "golden record approved", f"{group['name']}: {', '.join(m['id'] for m in group['members'])}")

    def call_tool(self, person: str, tool: str) -> dict:
        if person not in PEOPLE:
            raise Refused("Unknown token")
        name, group = PEOPLE[person]
        if tool not in policy.TOOLS:
            raise Refused(f"Unknown tool {tool}")
        if tool not in self.live[group]:
            self.log(name, "tool call refused", f"{tool}: {group} is not assigned")
            raise Refused(f"{group} is not assigned to {tool}")
        self.log(name, "tool call", tool)
        if tool == "site_enrollment":
            rows = [{"site": s, "name": n, "status": st, "enrolled": e} for s, n, st, e in SITES]
            return {"rows": rows}
        groups = mdm.match()
        golden = [g for g in groups if g["key"] in self.golden]
        held = [g for g in groups if g["key"] not in self.golden]
        if tool == "supplier_spend":
            rows = [{"supplier": g["name"], "tax_id": g["tax_id"], "spend_usd": g["spend_usd"]} for g in golden]
        else:
            rows = [{"supplier": g["name"], "tax_id": g["tax_id"], "bank_account": g["members"][0]["bank_account"]} for g in golden]
        return {
            "rows": rows,
            "not_yet_mastered": {"suppliers": len(held), "spend_usd": sum(g["spend_usd"] for g in held)},
        }

    def test_change(self, change_id: str) -> dict:
        candidate = policy.apply(self.live, change_id)
        results = policy.run_protocol(candidate)
        run = {"fingerprint": policy.fingerprint(candidate), "results": results,
               "passed": all(r["passed"] for r in results)}
        self.tested[change_id] = run
        failed = [r["id"] for r in results if not r["passed"]]
        self.log(AUTHOR, "protocol run", f"{change_id}: {'failed ' + ', '.join(failed) if failed else 'all passed'}")
        return run

    def release(self, change_id: str, approver: str) -> dict:
        run = self.tested.get(change_id)
        reason = None
        if any(r["change"] == change_id for r in self.released):
            reason = "Already released"
        elif run is None:
            reason = "Run the protocol first"
        elif run["fingerprint"] != policy.fingerprint(policy.apply(self.live, change_id)):
            reason = "Results are stale: the live policy changed since the run. Run the protocol again"
        elif not run["passed"]:
            reason = "A protocol step failed"
        elif policy.is_gxp(change_id) and (approver == AUTHOR or approver not in QA_APPROVERS):
            reason = "This change touches GxP data: the author cannot approve it, quality assurance must"
        if reason:
            self.log(approver, "release refused", f"{change_id}: {reason}")
            raise Refused(reason)
        self.live = policy.apply(self.live, change_id)
        record = {
            "change": change_id,
            "title": policy.CHANGES[change_id]["title"],
            "gxp": policy.is_gxp(change_id),
            "author": AUTHOR,
            "approver": approver,
            "configuration": run["fingerprint"],
            "results": run["results"],
            "terraform": policy.terraform(change_id),
        }
        self.released.append(record)
        self.log(approver, "change released", f"{change_id} at configuration {run['fingerprint']}")
        return record

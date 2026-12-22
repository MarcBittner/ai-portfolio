"""Stand-in for the CRM: the agents may write score fields and nothing else."""

import hashlib
import json

WRITABLE = {"Deal_Score__c", "Deal_Score_Reason__c", "Risk_Adjusted_iACV__c", "Score_Run_Id__c"}


class Refused(Exception):
    pass


class Crm:
    def __init__(self):
        self.records = {}
        self.audit = []

    def log(self, actor, action, opp, detail):
        prev = self.audit[-1]["hash"] if self.audit else ""
        entry = {"seq": len(self.audit) + 1, "actor": actor, "action": action, "opp": opp, "detail": detail}
        entry["hash"] = hashlib.sha256((prev + json.dumps(entry, sort_keys=True)).encode()).hexdigest()[:16]
        self.audit.append(entry)

    def write(self, actor, opp, fields):
        blocked = sorted(set(fields) - WRITABLE)
        if blocked:
            self.log(actor, "write refused", opp, "blocked fields: " + ", ".join(blocked))
            raise Refused(f"Agents cannot write {', '.join(blocked)}. Nothing was saved.")
        self.records.setdefault(opp, {}).update(fields)
        self.log(actor, "write", opp, fields)

    def verify(self):
        prev = ""
        for entry in self.audit:
            body = {k: v for k, v in entry.items() if k != "hash"}
            if hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()[:16] != entry["hash"]:
                return False
            prev = entry["hash"]
        return True

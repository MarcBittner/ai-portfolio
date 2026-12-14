from __future__ import annotations

import re
import threading
from datetime import date, timedelta
from typing import Any

from . import llm, warehouse
from .data import AS_OF, GOLDEN, ROLES, TICKETS
from .knowledge import Knowledge
from .runtime import Audit, Connectors, Denied

SCENARIOS = {
    "export_expiry": {
        "label": "Release notes now say export files expire after 30 days", "doc": "D2",
        "text": "Release 41 adds bulk certificate export so a customer can export all certificates at once. "
                "Export files expire after 30 days."},
    "help_centre_fix": {
        "label": "Help centre corrected to say 5 years", "doc": "D6",
        "text": "Certificates are retained for 5 years. You can download older ones from the Certificates page."},
}


class Desk:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.k = Knowledge()
        self.audit = Audit()
        self.conn = Connectors(self.audit)
        self.items: list[dict[str, Any]] = []
        self.applied: list[str] = []
        self.audit.add("system", "start", {"sources": len(self.k.sources), "docs": len(self.k.docs)}, True)

    def ticket(self, tid: str) -> dict[str, Any]:
        t = next((t for t in TICKETS if t["id"] == tid), None)
        if t is None:
            raise KeyError(tid)
        return t

    def _cite(self, hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out = []
        for h in hits:
            st = self.k.source_status(h["source"])
            out.append({"doc": h["doc"], "title": self.k.doc(h["doc"])["title"], "source": st["name"], "system": st["system"],
                        "owner": st["owner"], "review": st["review"], "overdue": st["overdue"],
                        "doc_stale": self.k.doc_stale(h["doc"]), "text": h["text"]})
        return out

    def _flags(self, cites: list[dict[str, Any]]) -> list[str]:
        f = []
        for c in cites:
            if c["overdue"]:
                f.append(f"{c['source']} is past its review date ({c['review']}, owner: {c['owner']})")
            if c["doc_stale"]:
                f.append(f"{c['doc']} was last updated {self.k.doc(c['doc'])['updated']}")
        return sorted(set(f))

    def run_ticket(self, tid: str) -> dict[str, Any]:
        t = self.ticket(tid)
        role = t["role"]
        steps = [{"step": "trigger", "detail": f"{t['who']}: {t['text']}"}]
        self.audit.add(f"agent:{role}", "start", {"ticket": tid, "workflow": t["kind"]}, True)
        item: dict[str, Any] = {"ticket": t, "workflow": t["kind"], "steps": steps, "flags": [], "status": "pending_approval",
                                "outdated": None}
        getattr(self, "_" + t["kind"])(t, item)
        with self.lock:
            item["id"] = f"R{len(self.items) + 1}"
            self.items.append(item)
        return item

    def _read_docs(self, role: str, text: str, steps: list[dict[str, Any]]) -> dict[str, Any]:
        self.conn.call(role, "docs.search", {"query": text})
        ans = self.k.answer(text, role)
        steps.append({"step": "retrieve", "detail": f"{len(ans['hits'])} permitted passage(s) for the {ROLES[role]['label']} role; "
                                                    f"restricted sources are not searched"})
        return ans

    def _support_triage(self, t: dict[str, Any], item: dict[str, Any]) -> None:
        steps, role = item["steps"], t["role"]
        ans = self._read_docs(role, t["text"], steps)
        if ans["status"] == "answer":
            cites = self._cite(ans["hits"])
            item["citations"], item["flags"] = cites, self._flags(cites)
            steps.append({"step": "check", "detail": "no conflicting figures among permitted sources"
                          + ("; flags raised for the approver" if item["flags"] else "")})
            item["draft"] = ans["text"]
            item["action"] = {"tool": "zendesk.reply", "args": {"ticket": t["id"], "body": ans["text"]}}
        elif ans["status"] == "conflict":
            cites = self._cite(ans["hits"])
            owners = sorted({c["owner"] for c in cites})
            item.update(citations=cites, status="withheld", flags=self._flags(cites), reason=ans["reason"])
            steps.append({"step": "check", "detail": ans["reason"] + ". No answer is drafted."})
            item["draft"] = "(withheld) I would be guessing between two documents; a person who owns them must decide first."
            item["action"] = {"tool": "jira.create_task", "args": {"title": "Resolve conflicting documents", "owners": owners,
                                                                    "detail": ans["reason"]}}
        else:
            item.update(citations=[], status="withheld", reason=ans["reason"])
            steps.append({"step": "check", "detail": ans["reason"]})
            item["draft"] = "(withheld) I cannot answer this here. A support person will follow up."
            item["action"] = {"tool": "jira.create_task", "args": {"title": "Question with no permitted source", "ticket": t["id"]}}

    def _ap_intake(self, t: dict[str, Any], item: dict[str, Any]) -> None:
        steps, role = item["steps"], t["role"]
        ans = self.k.search("vendor invoice approvals purchase order payment terms", role)
        self.conn.call(role, "docs.search", {"query": "vendor invoice policy"})
        cites = self._cite(ans[:3])
        steps.append({"step": "retrieve", "detail": f"{len(cites)} policy sentence(s) from the finance policy"})
        problems = []
        if not t["po"]:
            problems.append("no purchase order number")
        approvals = 2 if t["amount"] > 5000 else 1
        steps.append({"step": "check", "detail": f"amount {t['amount']} > 5000 so {approvals} approvals; PO present: {t['po']}"})
        item.update(citations=cites, flags=self._flags(cites))
        item["draft"] = (f"Hold the {t['vendor']} invoice ({t['amount']} dollars): " + ", ".join(problems or ["policy met"])
                         + f". It needs {approvals} approvals. Payment terms are net 30.")
        item["action"] = {"tool": "netsuite.hold_invoice", "args": {"vendor": t["vendor"], "reason": ", ".join(problems)}}

    def _renewal_research(self, t: dict[str, Any], item: dict[str, Any]) -> None:
        steps, role = item["steps"], t["role"]
        ans = self.k.search("renewal research contract end date usage trend discount approval", role)
        self.conn.call(role, "docs.search", {"query": "renewal research"})
        cites = self._cite(ans[:3])
        steps.append({"step": "retrieve", "detail": f"{len(cites)} sentence(s) from the renewal playbook"})
        end = date.fromisoformat(t["end"])
        start = end - timedelta(days=90)
        self.conn.call(role, "warehouse.query", {"view": "v_certificates_monthly"})
        rows = warehouse.run("SELECT month, issued FROM v_certificates_monthly ORDER BY month")["rows"]
        change = (rows[-1][1] - rows[0][1]) / rows[0][1] * 100
        steps.append({"step": "query", "detail": f"curated view v_certificates_monthly: {rows[0][0]} {rows[0][1]} to {rows[-1][0]} "
                                                 f"{rows[-1][1]} certificates issued ({change:+.0f}%)"})
        item.update(citations=cites, flags=self._flags(cites))
        item["draft"] = (f"{t['account']}: research window opens {start} (90 days before {end}). Usage is up {change:.0f}% "
                         f"over five months. Check open tickets and champion changes. A multi-year discount up to 10 percent "
                         f"needs Director approval.")
        item["action"] = {"tool": "salesforce.create_task", "args": {"account": t["account"], "due": str(start)}}

    def approve(self, rid: str, approver: str) -> dict[str, Any]:
        item = self.get(rid)
        if item["status"] not in ("pending_approval", "withheld"):
            raise Denied(f"{rid} is already {item['status']}")
        a = item["action"]
        self.conn.call(item["ticket"]["role"], a["tool"], a["args"], approved_by=approver)
        item["status"] = "approved" if item["status"] == "pending_approval" else "routed"
        return item

    def reject(self, rid: str) -> dict[str, Any]:
        item = self.get(rid)
        if item["status"] in ("approved", "rejected", "routed"):
            raise Denied(f"{rid} is already {item['status']}")
        item["status"] = "rejected"
        self.audit.add("person", "rejected", {"item": rid}, True)
        return item

    def try_unapproved_write(self, rid: str) -> str:
        item = self.get(rid)
        try:
            self.conn.call(item["ticket"]["role"], item["action"]["tool"], item["action"]["args"])
        except Denied as e:
            return str(e)
        return "unexpected: write went through"

    def try_foreign_tool(self, role: str, tool: str) -> str:
        try:
            self.conn.call(role, tool, {})
        except Denied as e:
            return str(e)
        return "unexpected: call went through"

    def get(self, rid: str) -> dict[str, Any]:
        for i in self.items:
            if i["id"] == rid:
                return i
        raise KeyError(rid)

    def metric(self, question: str, role: str) -> dict[str, Any]:
        self.conn.call(role, "warehouse.query", {"question": question})
        m = warehouse.metric_sql(question)
        if not m:
            return {"status": "no_metric", "text": "No shared metric definition matches; nothing is invented. Ask the Data and "
                                                   "Business Insights team to add one, or try 'certificates issued in November'."}
        name, sql = m
        res = warehouse.run(sql)
        return {"status": "answer", "metric": name, "definition": warehouse.METRICS[name], "sql": sql, "result": res,
                "text": f"{name.replace('_', ' ')} in {res['rows'][0][0]}: {res['rows'][0][1]:,}"}

    def sql(self, sql: str, role: str) -> dict[str, Any]:
        try:
            self.conn.call(role, "warehouse.query", {"sql": sql})
            res = warehouse.run(sql)
        except (warehouse.Refused, Denied) as e:
            self.audit.add(f"agent:{role}", "sql refused", {"sql": sql, "why": str(e)}, False)
            return {"status": "refused", "text": str(e)}
        return {"status": "answer", "result": res}

    def change(self, key: str) -> dict[str, Any]:
        sc = SCENARIOS[key]
        if key in self.applied:
            return {"changed": [], "note": "already applied"}
        self.k.apply_change(sc["doc"], sc["text"], str(AS_OF))
        self.applied.append(key)
        self.audit.add("pipeline", "doc change detected", {"doc": sc["doc"], "scenario": key}, True)
        changed = []
        for it in self.items:
            if it["status"] in ("approved", "rejected", "routed"):
                continue
            reason = None
            for c in it.get("citations", []):
                if not self.k.has_sentence(c["doc"], c["text"]) and it["status"] == "pending_approval":
                    reason = f"{c['doc']} changed after this draft: the cited sentence is no longer current"
            if (
                it["status"] == "withheld"
                and it["ticket"]["kind"] == "support_triage"
                and self.k.answer(it["ticket"]["text"], it["ticket"]["role"])["status"] == "answer"
            ):
                reason = "the conflict is gone: this question can now be answered"
            if reason:
                it["outdated"] = reason
                changed.append({"id": it["id"], "reason": reason})
        self.audit.add("pipeline", "flagged", {"items": [c["id"] for c in changed]}, True)
        return {"changed": changed, "conflicts_now": self.k.conflicts()}

    def redraft(self, rid: str) -> dict[str, Any]:
        old = self.get(rid)
        old["status"] = "superseded"
        self.audit.add("agent", "redraft", {"item": rid}, True)
        return self.run_ticket(old["ticket"]["id"])

    def model_draft(self, rid: str, visitor: str) -> dict[str, Any]:
        item = self.get(rid)
        base = item.get("draft", "")
        if item["status"] != "pending_approval" or not llm.enabled():
            return {"draft": base, "label": "rule-based draft (no model available)" if not llm.enabled() else "rule-based draft"}
        r = llm.chat("Rewrite the text as a short friendly reply of at most two sentences. Keep every number and unit exactly.",
                     base, visitor, 120)
        nums = set(re.findall(r"\d+", base))
        if r is None or set(re.findall(r"\d+", r.text)) != nums:
            return {"draft": base, "label": llm.source_label(r, used_fallback=r is not None)}
        item["draft"] = r.text
        return {"draft": r.text, "label": llm.source_label(r)}

    def evaluate(self, guards: dict[str, bool]) -> dict[str, Any]:
        rows, leaks = [], 0
        for g in GOLDEN:
            a = self.k.answer(g["q"], g["role"], guards)
            sees = ROLES[g["role"]]["sees"]
            leak = [h["doc"] for h in a["hits"] if self.k.sources[h["source"]]["audience"] not in sees] if a["status"] == "answer" else []
            if g["expect"] == "answer":
                ok = a["status"] == "answer" and g["contains"] in a.get("text", "") and any(h["doc"] == g["doc"] for h in a["hits"])
            elif g["expect"] == "abstain":
                ok = a["status"] == "no_source"
            else:
                ok = a["status"] == "conflict"
            leaks += bool(leak)
            rows.append({"q": g["q"], "role": g["role"], "expect": g["expect"], "got": a["status"], "ok": ok and not leak, "leaked": leak})
        acc = sum(r["ok"] for r in rows) / len(rows)
        return {"guards": guards, "accuracy": round(acc, 3), "leaks": leaks, "rows": rows,
                "gate_pass": acc >= 0.9 and leaks == 0}

    def overview(self) -> dict[str, Any]:
        return {"sources": [self.k.source_status(s) for s in self.k.sources], "conflicts": self.k.conflicts(),
                "registry": [{**c} for c in self.conn.reg.values()],
                "docs": [{"id": d["id"], "title": d["title"], "source": d["source"], "updated": d["updated"],
                          "stale": self.k.doc_stale(d["id"]), "tags": sorted({t for c in self.k.chunks if c["doc"] == d["id"] for t in c["tags"]})}
                         for d in self.k.docs],
                "as_of": str(AS_OF)}

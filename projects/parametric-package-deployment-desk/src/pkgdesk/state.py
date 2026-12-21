import csv
import hashlib
import io
import re

from pkgdesk import bim, engine, standards

STAGES = [("kickoff", "Kickoff"), ("standards", "Customer standards"), ("cad", "CAD/BIM sync"),
          ("calc", "Engine run"), ("qa", "QA gate"), ("delivered", "Package delivered")]


class Project:
    def __init__(self, pid: str):
        meta = bim.PROJECTS[pid]
        self.pid = pid
        self.meta = meta
        self.std_id = meta["standard"]
        self.std_text = standards.RAW[self.std_id]
        self.std = standards.parse(self.std_text)
        self.confirmed = False
        self.delivered = None
        self.items = [dict(i, resolved=None) for i in bim.export(pid)]
        self.log = [f"Kickoff: {meta['title']} for {meta['customer']}, BIM export of {len(self.items)} feeders received"]
        self._classify()

    def _classify(self):
        for it in self.items:
            kind, proposal = bim.classify(it["tag"], self.std["tag_pattern"])
            it["kind"], it["proposal"] = kind, proposal
            if it["resolved"] and not re.match(self.std["tag_pattern"], it["resolved"]):
                it["resolved"] = None
            if kind == "ok" and not it["resolved"]:
                it["resolved"] = it["tag"]

    def set_standards(self, text: str):
        self.std = standards.parse(text)
        self.std_text = text
        self.confirmed = False
        self.delivered = None
        self._classify()
        self.log.append(f"Standards edited: {self.std['name']}, {self.std['voltage_v']} V {self.std['phase']}, drop limit {self.std['max_drop_pct']}%")

    def confirm(self):
        self.confirmed = True
        self.log.append("Customer standards confirmed with the customer's engineer")

    def apply_renames(self) -> int:
        n = 0
        for it in self.items:
            if it["kind"] == "rename" and not it["resolved"]:
                it["resolved"] = it["proposal"]
                n += 1
        self.delivered = None
        self.log.append(f"Applied {n} tag renames to the customer convention")
        return n

    def fix(self, guid: str, tag: str | None, length_ft: float | None):
        it = next((i for i in self.items if i["guid"] == guid), None)
        if it is None:
            raise KeyError(guid)
        if tag is not None:
            if not re.match(self.std["tag_pattern"], tag):
                raise ValueError(f"tag does not match {self.std['tag_pattern']}")
            it["resolved"] = tag
        if length_ft is not None:
            if not 1 <= length_ft <= 5000:
                raise ValueError("length_ft must be 1 to 5000")
            it["length_ft"] = length_ft
        self.delivered = None
        self.log.append(f"Fixed {guid}: tag={tag or 'unchanged'} length={length_ft or 'unchanged'}")

    def split(self, guid: str):
        it = next((i for i in self.items if i["guid"] == guid), None)
        if it is None:
            raise KeyError(guid)
        if not it["resolved"] or it["resolved"].endswith(("-A", "-B")):
            raise ValueError("feeder needs a conforming tag that is not already split")
        a = dict(it, guid=guid + "-a", tag=it["resolved"] + "-A", resolved=it["resolved"] + "-A", kw=it["kw"] / 2, kind="ok")
        b = dict(it, guid=guid + "-b", tag=it["resolved"] + "-B", resolved=it["resolved"] + "-B", kw=it["kw"] / 2, kind="ok")
        i = self.items.index(it)
        self.items[i:i + 1] = [a, b]
        self.delivered = None
        self.log.append(f"Split {it['resolved']} into two feeders of {a['kw']:g} kW")

    def rows(self) -> list[dict]:
        out = []
        for it in self.items:
            if it["length_ft"] is None:
                r = {"kw": it["kw"], "length_ft": None, "ok": False, "reason": "length missing in the BIM export", "conductor": None,
                     "sets": None, "drop_pct": None, "amps": None, "breaker_a": None, "load_pct": None}
            else:
                r = engine.size(it["kw"], it["length_ft"], self.std)
            hits = engine.evaluate_rules(r, self.std) if r["ok"] or r.get("amps") else []
            out.append({"guid": it["guid"], "bim_tag": it["tag"], "tag": it["resolved"], "tag_status": it["kind"],
                        "proposal": it["proposal"], "label": engine.label(r), "rule_hits": hits, **r})
        return out

    def checks(self, rows: list[dict]) -> list[dict]:
        bad_tags = [r["bim_tag"].strip() for r in rows if not r["tag"]]
        no_len = [r["bim_tag"].strip() for r in rows if r["length_ft"] is None]
        unsized = [r["tag"] or r["bim_tag"].strip() for r in rows if not r["ok"] and r["length_ft"] is not None]
        blocks = [f"{r['tag'] or r['bim_tag'].strip()}: {h['rule']}" for r in rows for h in r["rule_hits"] if h["severity"] == "block"]
        warns = [f"{r['tag'] or r['bim_tag'].strip()}: {h['rule']}" for r in rows for h in r["rule_hits"] if h["severity"] == "warn"]
        return [
            {"id": "standards", "label": "Customer standards confirmed", "pass": self.confirmed, "blocking": True,
             "detail": "confirmed" if self.confirmed else "press Confirm standards after the customer's engineer signs off"},
            {"id": "tags", "label": "Every tag follows the customer convention", "pass": not bad_tags, "blocking": True,
             "detail": "all conform" if not bad_tags else "unresolved: " + ", ".join(bad_tags)},
            {"id": "data", "label": "Every feeder has a length", "pass": not no_len, "blocking": True,
             "detail": "complete" if not no_len else "missing length: " + ", ".join(no_len)},
            {"id": "sizing", "label": "Every feeder sized inside the drop limit", "pass": not unsized, "blocking": True,
             "detail": "all sized" if not unsized else "cannot size: " + ", ".join(unsized)},
            {"id": "rules", "label": "Customer blocking rules clear", "pass": not blocks, "blocking": True,
             "detail": "clear" if not blocks else "; ".join(blocks)},
            {"id": "warn", "label": "Warnings for the reviewing engineer", "pass": True, "blocking": False,
             "detail": "; ".join(warns) if warns else "none"},
        ]

    def stages(self, rows: list[dict], checks: list[dict]) -> list[dict]:
        by = {c["id"]: c["pass"] for c in checks}
        done = {"kickoff": True, "standards": self.confirmed, "cad": by["tags"] and by["data"],
                "calc": by["sizing"] and by["tags"] and by["data"],
                "qa": all(c["pass"] for c in checks if c["blocking"]), "delivered": self.delivered is not None}
        cur = next((k for k, _ in STAGES if not done[k]), None)
        return [{"id": k, "label": lab, "state": "done" if done[k] else ("current" if k == cur else "todo")} for k, lab in STAGES]

    def schedule_csv(self, rows: list[dict]) -> str:
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(["tag", "kw", "length_ft", "amps", "breaker_a", "conductor", "drop_pct", "load_pct"])
        for r in rows:
            w.writerow([r["tag"], f"{r['kw']:g}", r["length_ft"], r["amps"], r["breaker_a"], r["label"], r["drop_pct"], r["load_pct"]])
        return buf.getvalue()

    def deliver(self) -> dict:
        rows = self.rows()
        checks = self.checks(rows)
        failing = [c for c in checks if c["blocking"] and not c["pass"]]
        if failing:
            raise PermissionError("Delivery refused: " + "; ".join(f"{c['label']} ({c['detail']})" for c in failing))
        csv_text = self.schedule_csv(rows)
        digest = hashlib.sha256(csv_text.encode()).hexdigest()
        p = self.std["sheet_prefix"]
        sheets = [{"sheet": f"{p}-E-001", "title": "Feeder schedule", "rev": "A"},
                  {"sheet": f"{p}-E-002", "title": "Tag reconciliation log", "rev": "A"},
                  {"sheet": f"{p}-E-003", "title": "Calculation basis and customer standards", "rev": "A"},
                  {"sheet": f"{p}-E-004", "title": "Open warnings for engineer of record", "rev": "A"}]
        warns = [c["detail"] for c in checks if c["id"] == "warn"][0]
        self.delivered = {
            "register": sheets, "schedule_sha256": digest, "feeders": len(rows),
            "pm_payload": {"title": f"Package rev A delivered: {self.meta['title']}", "project": self.pid,
                           "labels": ["engineering-package", "rev-A", "needs-engineer-of-record-review"],
                           "attachments": [s["sheet"] for s in sheets], "schedule_sha256": digest,
                           "open_warnings": warns, "transport": "simulated, nothing was sent"},
        }
        self.log.append(f"Package rev A delivered: {len(sheets)} sheets, {len(rows)} feeders, sha256 {digest[:12]}")
        return self.delivered

    def compare(self) -> list[dict]:
        out = []
        rows_in = [(i["kw"], i["length_ft"]) for i in self.items if i["length_ft"] is not None]
        for sid, text in standards.RAW.items():
            std = standards.parse(text)
            res = [engine.size(kw, ln, std) for kw, ln in rows_in]
            ok = [r for r in res if r["ok"]]
            out.append({"standard": sid, "name": std["name"], "volts": f"{std['voltage_v']} V {std['phase']}",
                        "sized": len(ok), "of": len(res), "parallel_sets": sum(r["sets"] for r in ok),
                        "max_drop_pct": max((r["drop_pct"] for r in ok), default=None),
                        "current": sid == self.std_id})
        return out

    def view(self) -> dict:
        rows = self.rows()
        checks = self.checks(rows)
        return {"id": self.pid, "title": self.meta["title"], "customer": self.meta["customer"], "site": self.meta["site"],
                "standards_yaml": self.std_text, "standard": {k: v for k, v in self.std.items() if k != "rules"},
                "confirmed": self.confirmed, "rows": rows, "checks": checks, "stages": self.stages(rows, checks),
                "compare": self.compare(), "delivered": self.delivered, "log": self.log,
                "bim_sample": self.items[:2] and bim.export(self.pid)[:2]}


class Desk:
    def __init__(self):
        self.projects = {pid: Project(pid) for pid in bim.PROJECTS}
        self.notes = [
            {"id": 1, "project": "hall-2-800vdc", "kind": "requirement", "text": "BIM export carries tags with underscores and trailing spaces; convention needs a normaliser.", "status": "shipped"},
            {"id": 2, "project": "substation-b-480v", "kind": "requirement", "text": "Customer wants a hard split rule above 600 kW on one feeder.", "status": "shipped"},
        ]


DESK = Desk()


def reset():
    global DESK
    DESK = Desk()

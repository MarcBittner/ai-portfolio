"""Triage, go-live readiness and status reporting over the sample interface."""
from . import data, hl7


class Refused(Exception):
    pass


class Desk:
    def __init__(self) -> None:
        self.sites = {s["id"]: {**s, "signoffs": dict(s["signoffs"])} for s in data.SITES}
        self.crosswalk = {k: dict(v) for k, v in data.CROSSWALK.items()}
        self.messages = {m["id"]: m for m in data.messages()}
        self.items = data.items()
        self.log: list[str] = ["Interface engine change freeze starts 2 days before any go-live."]
        self.placed: set[tuple[str, str]] = set()
        for m in self.messages.values():
            self.run(m)

    def check(self, m: dict) -> dict | None:
        """First reason the message cannot be delivered, or None."""
        msg, site = hl7.parse(m["raw"]), m["site"]
        placer = hl7.field(msg, "ORC", 2)
        if m["kind"] == "result":
            if not placer:
                return {"code": "no_order_number", "where": "ORC-2", "owner": "Integration engineering",
                        "why": "The result has no order number from the hospital, so Epic cannot file it to the order.",
                        "action": "relink"}
            return None
        if (site, placer) in self.placed:
            return {"code": "duplicate", "where": "ORC-2", "owner": "Production support",
                    "why": f"Order {placer} was already received. Sending it on would order the test twice.",
                    "action": "discard"}
        code = hl7.field(msg, "OBR", 4)
        if code not in self.crosswalk[site]:
            return {"code": "unmapped_test", "where": "OBR-4", "owner": "Integration engineering",
                    "why": f"The hospital sent test code {code}, which the interface does not map to a lab test.",
                    "action": "map"}
        if not hl7.field(msg, "ORC", 12):
            return {"code": "no_provider", "where": "ORC-12", "owner": "Customer's Epic team",
                    "why": "No ordering provider, which a lab needs before it can accept the order.",
                    "action": "ask_site"}
        if not hl7.field(msg, "OBR", 15):
            return {"code": "no_specimen", "where": "OBR-15", "owner": "Customer's Epic team",
                    "why": "No specimen source, so the lab cannot tell bone marrow from blood.",
                    "action": "ask_site"}
        return None

    def run(self, m: dict) -> None:
        problem = self.check(m)
        m["problem"] = problem
        m["status"] = "held" if problem else "delivered"
        if not problem and m["kind"] == "order":
            self.placed.add((m["site"], hl7.field(hl7.parse(m["raw"]), "ORC", 2)))

    def held(self, message_id: str) -> dict:
        m = self.messages.get(message_id)
        if not m or m["status"] != "held":
            raise Refused("That message is not on hold.")
        return m

    def act(self, message_id: str, action: str, lab_code: str = "") -> str:
        m = self.held(message_id)
        problem, site = m["problem"], self.sites[m["site"]]
        if action == "corrected":
            if not m.get("asked"):
                raise Refused("Ask the site to correct it first.")
            m["raw"] = data.CORRECTED[message_id]
            note = f"{message_id}: corrected order received from {site['name']} and replayed."
        elif action != problem["action"]:
            raise Refused("That step does not fix this problem.")
        elif action == "map":
            if lab_code not in ("MRD-BM", "MRD-BLOOD"):
                raise Refused("Choose the lab test this code means.")
            code = hl7.field(hl7.parse(m["raw"]), "OBR", 4)
            self.crosswalk[m["site"]][code] = lab_code
            replayed = [o for o in self.messages.values()
                        if o["status"] == "held" and o["site"] == m["site"] and o["problem"]["code"] == "unmapped_test"]
            for other in replayed:
                self.run(other)
            self.close("R-1" if m["site"] == "lakeshore" else "")
            note = f"Change: {site['name']} code {code} now maps to {lab_code}. Replayed {len(replayed)} held orders."
            self.log.append(note)
            return note
        elif action == "relink":
            msg = hl7.parse(m["raw"])
            filler = hl7.field(msg, "ORC", 3)
            placer = data.FILLER_ORDERS[filler]
            lines = m["raw"].split("\r")
            for i, line in enumerate(lines):
                f = line.split("|")
                if f[0] in ("ORC", "OBR"):
                    f[2] = placer
                    lines[i] = "|".join(f)
            m["raw"] = "\r".join(lines)
            note = f"{message_id}: relinked to order {placer} using lab order {filler}, then replayed."
        elif action == "discard":
            m["status"], m["problem"] = "discarded", None
            note = f"{message_id}: duplicate discarded. The first order stands."
            self.log.append(note)
            return note
        else:
            if m.get("asked"):
                raise Refused("Already asked. Waiting on the site.")
            m["asked"] = True
            item = {"id": f"R-{len(self.items) + 1}", "type": "Issue", "site": m["site"], "open": True,
                    "title": f"{message_id}: {problem['why']}", "owner": problem["owner"], "due_in": 1}
            self.items.append(item)
            m["item"] = item["id"]
            note = f"{message_id}: sent back to {site['name']}. Tracked as {item['id']}, due tomorrow."
            self.log.append(note)
            return note
        self.run(m)
        self.close(m.get("item", ""))
        self.log.append(note)
        return note

    def close(self, item_id: str) -> None:
        for item in self.items:
            if item["id"] == item_id:
                item["open"] = False

    def sign(self, site_id: str, key: str) -> None:
        site = self.sites.get(site_id)
        if not site or key not in site["signoffs"]:
            raise Refused("Unknown sign-off.")
        site["signoffs"][key] = not site["signoffs"][key]
        if site_id == "lakeshore" and key == "support" and site["signoffs"][key]:
            self.close("R-3")
        self.log.append(f"{site['name']}: {key} sign-off {'recorded' if site['signoffs'][key] else 'withdrawn'}.")

    def readiness(self, site_id: str) -> dict:
        site = self.sites[site_id]
        wanted = data.TEST_ORDERS[site_id]
        missing = [c for c in wanted if c not in self.crosswalk[site_id]]
        held = [m["id"] for m in self.messages.values() if m["site"] == site_id and m["status"] == "held"]
        overdue = [i["id"] for i in self.items if i["site"] == site_id and i["open"] and i["due_in"] < 0]
        checks = [
            {"name": "Test orders map to a lab test", "ok": not missing,
             "detail": f"{len(wanted) - len(missing)} of {len(wanted)} codes built"
             + (f", missing {', '.join(missing)}" if missing else "")},
            {"name": "No messages on hold", "ok": not held, "detail": ", ".join(held) or "none"},
            {"name": "No overdue risks or issues", "ok": not overdue, "detail": ", ".join(overdue) or "none"},
            {"name": "Downtime procedure signed off", "ok": site["signoffs"]["downtime"], "key": "downtime",
             "detail": "Laboratory operations"},
            {"name": "Support handoff accepted", "ok": site["signoffs"]["support"], "key": "support",
             "detail": "Customer support lead"},
        ]
        return {**site, "checks": checks, "ready": all(c["ok"] for c in checks)}

    def report(self) -> str:
        held = [m for m in self.messages.values() if m["status"] == "held"]
        delivered = sum(m["status"] == "delivered" for m in self.messages.values())
        lines = ["Weekly status: Epic orders and results",
                 f"Traffic: {delivered} delivered, {len(held)} on hold."]
        lines += [f"  On hold {m['id']} ({self.sites[m['site']]['name']}), owner {m['problem']['owner']}: "
                  f"{m['problem']['why']}" for m in held]
        for s in self.sites.values():
            if s["go_live_in"] is None:
                continue
            r = self.readiness(s["id"])
            blockers = "; ".join(f"{c['name']} ({c['detail']})" for c in r["checks"] if not c["ok"])
            verdict = "GO" if r["ready"] else f"NOT READY: {blockers}"
            lines.append(f"{s['name']}, go-live in {s['go_live_in']} days: {verdict}")
        late = [i for i in self.items if i["open"] and i["due_in"] < 0]
        lines.append(f"Overdue: {len(late)}")
        lines += [f"  {i['id']} {i['title']} ({i['owner']}, {-i['due_in']} days late)" for i in late]
        return "\n".join(lines)

    def state(self) -> dict:
        return {
            "messages": [{**m, "site_name": self.sites[m["site"]]["name"], "raw": m["raw"].split("\r")}
                         for m in self.messages.values()],
            "sites": [self.readiness(s) for s in self.sites],
            "items": [{**i, "site_name": self.sites[i["site"]]["name"]} for i in self.items],
            "log": self.log,
        }

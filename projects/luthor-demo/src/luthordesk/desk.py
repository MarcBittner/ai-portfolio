"""Review desk: assets, precedent reuse, legal escalation and the audit chain. State lives in process memory."""

import hashlib
import re
import threading
import time
from collections import OrderedDict

from . import audit, seed
from .rules import RULES, check_document, claims

KINDS = {"flyer": "Fund flyer", "fact_sheet": "Fact sheet", "pitch_book": "Pitch book page",
         "social": "Social post", "sms": "SMS"}
ROLES = ("marketing", "compliance", "legal")
STANCES = ("prohibit", "permit_with_wording")
MAX_ASSETS = 60
MIN_SIMILARITY = 0.3

_NUM = re.compile(r"\d+(?:\.\d+)?")
_WORD = re.compile(r"[a-z][a-z'-]*")
_STOP = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "is", "it",
    "of", "on", "or", "our", "so", "that", "the", "this", "to", "we", "with", "you", "your",
})
_SLOT = re.compile(r"\{(\d+)\}")


class Refused(Exception):
    pass


class Forbidden(Exception):
    pass


class NotFound(KeyError):
    pass


def _words(text: str) -> set[str]:
    return set(_WORD.findall(text.lower())) - _STOP


def _render(wording: str, numbers: list[str]) -> str | None:
    try:
        return _SLOT.sub(lambda m: numbers[int(m[1])], wording)
    except IndexError:
        return None


def _templated(original: str, wording: str) -> str | None:
    """Turn a reviewer's wording into a precedent template, or None if it holds a number the original lacks."""
    order: dict[str, int] = {}
    for n in _NUM.findall(original):
        order.setdefault(n, len(order))
    if set(_NUM.findall(wording)) - set(order):
        return None
    return _NUM.sub(lambda m: f"{{{order[m[0]]}}}", wording)


class Desk:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.assets: OrderedDict[str, dict] = OrderedDict()
            self.precedents = [{**p, "used_by": list(p["used_by"]), "source": "past decision"} for p in seed.PRECEDENTS]
            self.interps: list[dict] = []
            self.escalations: list[dict] = []
            self.citations = {k: f"Marketing Policy {v['section']}" for k, v in RULES.items()}
            self.seed_ids = {a["asset_id"] for a in seed.ASSETS}
            self.counter = 100 + len(seed.ASSETS)
            for a in seed.ASSETS:
                self.create_asset(a["kind"], a["title"], a["fund"], a["owner"], a["text"], "marketing",
                                  a["reviewer"], a["asset_id"])
            for e in seed.ESCALATIONS:
                self.escalate(e["asset"], e["n"], e["by"], "compliance", e["reason"])

    @staticmethod
    def _need(role: str, wanted: str) -> None:
        if role != wanted:
            raise Forbidden(f"This step belongs to {wanted}. You are acting as {role}.")

    def _find(self, asset_id: str) -> dict:
        try:
            return self.assets[asset_id]
        except KeyError:
            raise NotFound("No such asset. Open the queue again.") from None

    @staticmethod
    def _log(asset: dict, actor: str, role: str, action: str, detail: str) -> None:
        audit.append(asset["audit"], actor, role, action, detail)

    def create_asset(self, kind: str, title: str, fund: str, owner: str, text: str, role: str,
                     reviewer: str | None = None, asset_id: str | None = None) -> dict:
        self._need(role, "marketing")
        if kind not in KINDS:
            raise Refused("Unknown asset type.")
        if len(text.strip()) < 10:
            raise Refused("Paste at least one sentence.")
        with self.lock:
            if not asset_id:
                self.counter += 1
                asset_id = f"A-{self.counter}"
            checked = [{**c, "decision": None, "escalation": None} for c in check_document(text)]
            asset = {"id": asset_id, "kind": kind, "title": title.strip() or KINDS[kind], "fund": fund.strip(),
                     "owner": owner, "reviewer": reviewer or seed.COMPLIANCE_TEAM[len(self.assets) % 3],
                     "status": "in review", "created_at": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
                     "claims": checked, "audit": []}
            self._log(asset, owner, "marketing", "submitted", f"{asset['title']}: {len(checked)} claims")
            for c in checked:
                for f in c["findings"]:
                    self._log(asset, "checker", "system", "flagged",
                              f"claim {c['n'] + 1}, {f['section']} {f['title']}")
                for i in self._matching(c):
                    self._log(asset, "checker", "system", "interpretation applies",
                              f"claim {c['n'] + 1}: legal interpretation {i['id']}")
            self.assets[asset_id] = asset
            while len(self.assets) > MAX_ASSETS:
                oldest = next(k for k in self.assets if k not in self.seed_ids)
                del self.assets[oldest]
            return asset

    def get(self, asset_id: str) -> dict:
        with self.lock:
            return self.view(self._find(asset_id))

    def _matching(self, claim: dict) -> list[dict]:
        rules = {f["rule"] for f in claim["findings"]}
        low = claim["text"].lower()
        return [i for i in self.interps if rules & set(i["rules"]) and any(k in low for k in i["keywords"])]

    def suggestions(self, asset: dict, claim: dict) -> list[dict]:
        rules = {f["rule"] for f in claim["findings"]}
        numbers = _NUM.findall(claim["text"])
        words = _words(claim["text"])
        out = []
        for i in self._matching(claim):
            if i["stance"] != "permit_with_wording":
                continue
            wording = _render(i["wording"], numbers)
            if wording:
                out.append({"id": i["id"], "source": "legal interpretation", "wording": wording, "rule": i["rules"][0],
                            "times_used": i["times_used"], "used_by": i["used_by"], "decided_on": i["decided_on"],
                            "note": i["interpretation"]})
        for p in self.precedents:
            if p["rule"] not in rules or (p["fund"] and p["fund"] != asset["fund"]):
                continue
            if len(_NUM.findall(p["original"])) != len(numbers):
                continue
            theirs = _words(p["original"])
            if len(words & theirs) / len(words | theirs) < MIN_SIMILARITY:
                continue
            wording = _render(p["wording"], numbers)
            if wording:
                out.append({"id": p["id"], "source": "past decision", "wording": wording, "rule": p["rule"],
                            "times_used": p["times_used"], "used_by": p["used_by"], "decided_on": p["decided_on"],
                            "note": "Approved for: " + p["original"]})
        return sorted(out, key=lambda s: (s["source"] != "legal interpretation", -s["times_used"]))

    def view(self, asset: dict) -> dict:
        open_asset = asset["status"] != "approved"
        out_claims = []
        for c in asset["claims"]:
            flagged = bool(c["findings"])
            out_claims.append({
                **c,
                "findings": [{**f, "citation": self.citations[f["rule"]]} for f in c["findings"]],
                "open": flagged and not c["decision"],
                "precedents": self.suggestions(asset, c) if flagged and open_asset and not c["decision"] else [],
                "legal": [{k: i[k] for k in ("id", "stance", "interpretation", "wording")}
                          for i in self._matching(c)] if flagged else [],
                "escalation": self._esc_view(c["escalation"])})
        return {**self.summary(asset), "claims": out_claims, "audit": asset["audit"],
                "audit_check": audit.verify(asset["audit"]), "head": audit.head(asset["audit"]),
                "final_text": asset.get("final_text", "")}

    def summary(self, asset: dict) -> dict:
        flagged = [c for c in asset["claims"] if c["findings"]]
        return {"id": asset["id"], "kind": asset["kind"], "kind_label": KINDS[asset["kind"]], "title": asset["title"],
                "fund": asset["fund"], "owner": asset["owner"], "reviewer": asset["reviewer"],
                "status": asset["status"], "created_at": asset["created_at"], "claim_count": len(asset["claims"]),
                "flags": len(flagged), "open_flags": sum(1 for c in flagged if not c["decision"]),
                "legal_open": sum(1 for e in self.escalations if e["asset_id"] == asset["id"] and e["status"] == "open")}

    def queue(self) -> list[dict]:
        with self.lock:
            return [self.summary(a) for a in self.assets.values()]

    def _esc_view(self, esc_id: str | None) -> dict | None:
        return next((dict(e) for e in self.escalations if e["id"] == esc_id), None)

    @staticmethod
    def _open(asset: dict) -> None:
        if asset["status"] == "approved":
            raise Refused("This asset is already signed off.")

    @staticmethod
    def _flagged(asset: dict, n: int) -> dict:
        if not 0 <= n < len(asset["claims"]) or not asset["claims"][n]["findings"]:
            raise Refused("Only a flagged claim needs a decision.")
        return asset["claims"][n]

    def _not_waiting(self, claim: dict) -> None:
        esc = self._esc_view(claim["escalation"])
        if esc and esc["status"] == "open":
            raise Refused(f"Waiting on Legal ({esc['id']}). Legal's decision comes first.")

    def check_rewrite(self, asset: dict, n: int, text: str) -> list[dict]:
        document = self._revised(asset, {n: text})
        wanted = set(claims(text))
        return [f for c in check_document(document) if c["text"] in wanted for f in c["findings"]]

    @staticmethod
    def _revised(asset: dict, override: dict[int, str | None] | None = None) -> str:
        override = override or {}
        lines = []
        for c in asset["claims"]:
            d = c["decision"]
            text: str | None = c["text"]
            if d and d["action"] == "rewrite":
                text = d["text"]
            elif d and d["action"] == "remove":
                text = None
            text = override.get(c["n"], text)
            if text:
                lines.append(text)
        return "\n".join(lines)

    @staticmethod
    def _why(findings: list[dict]) -> str:
        return ", ".join(sorted({f"{f['section']} {f['title']}" for f in findings}))

    def decide(self, asset_id: str, n: int, action: str, reviewer: str, role: str, text: str = "",
               reason: str = "") -> dict:
        self._need(role, "compliance")
        with self.lock:
            asset = self._find(asset_id)
            self._open(asset)
            claim = self._flagged(asset, n)
            self._not_waiting(claim)
            if action == "rewrite":
                if not text.strip():
                    raise Refused("Write the replacement wording first.")
                banned = self._prohibited(claim, text)
                if banned:
                    self._log(asset, reviewer, role, "rewrite refused", f"claim {n + 1}: {banned}")
                    raise Refused(f"The new wording is {banned}.")
                left = self.check_rewrite(asset, n, text.strip())
                if left:
                    self._log(asset, reviewer, role, "rewrite refused", f"claim {n + 1} still breaks {self._why(left)}")
                    raise Refused(f"The new wording still breaks: {self._why(left)}.")
                claim["decision"] = {"action": "rewrite", "text": text.strip(), "by": reviewer, "source": "reviewer"}
                self._log(asset, reviewer, role, "rewrote", f"claim {n + 1}: {text.strip()}")
            elif action == "remove":
                claim["decision"] = {"action": "remove", "by": reviewer}
                self._log(asset, reviewer, role, "removed", f"claim {n + 1}")
            elif action == "waive":
                hard = [f for f in claim["findings"] if not RULES[f["rule"]]["waivable"]]
                if hard:
                    self._log(asset, reviewer, role, "waiver refused", f"claim {n + 1}: {self._why(hard)}")
                    raise Refused(f"Rule {self._why(hard)} cannot be waived. Rewrite or remove the claim.")
                if len(reason.strip()) < 15:
                    raise Refused("A waiver needs a written reason (at least 15 characters).")
                claim["decision"] = {"action": "waive", "reason": reason.strip(), "by": reviewer}
                self._log(asset, reviewer, role, "waived", f"claim {n + 1}: {reason.strip()}")
            else:
                raise Refused("Unknown action.")
            return self.view(asset)

    def _prohibited(self, claim: dict, text: str) -> str:
        rules = {f["rule"] for f in claim["findings"]}
        low = text.lower()
        for i in self.interps:
            if i["stance"] == "prohibit" and rules & set(i["rules"]):
                hit = next((k for k in i["keywords"] if k in low), None)
                if hit:
                    return f"prohibited by legal interpretation {i['id']} (\"{hit}\")"
        return ""

    def apply_source(self, asset_id: str, n: int, source_id: str, reviewer: str, role: str) -> dict:
        self._need(role, "compliance")
        with self.lock:
            asset = self._find(asset_id)
            self._open(asset)
            claim = self._flagged(asset, n)
            self._not_waiting(claim)
            if claim["decision"]:
                raise Refused("This claim already has a decision.")
            match = next((s for s in self.suggestions(asset, claim) if s["id"] == source_id), None)
            if not match:
                raise Refused(f"{source_id} does not apply to this claim.")
            left = self.check_rewrite(asset, n, match["wording"])
            if left:
                self._log(asset, reviewer, role, "precedent refused",
                          f"claim {n + 1}: {source_id} still breaks {self._why(left)}")
                raise Refused(f"{source_id} no longer passes the same checks: it breaks {self._why(left)}. "
                              "Write the wording yourself.")
            claim["decision"] = {"action": "rewrite", "text": match["wording"], "by": reviewer, "source": source_id}
            self._log(asset, reviewer, role, "applied precedent", f"claim {n + 1}: {source_id}: {match['wording']}")
            self._count_use(source_id, reviewer)
            return self.view(asset)

    def _count_use(self, source_id: str, who: str) -> None:
        for rec in (*self.precedents, *self.interps):
            if rec["id"] == source_id:
                rec["times_used"] += 1
                if who not in rec["used_by"]:
                    rec["used_by"].append(who)

    def escalate(self, asset_id: str, n: int, reviewer: str, role: str, reason: str) -> dict:
        self._need(role, "compliance")
        with self.lock:
            asset = self._find(asset_id)
            self._open(asset)
            claim = self._flagged(asset, n)
            if claim["decision"] or claim["escalation"]:
                raise Refused("This claim already has a decision or is with Legal.")
            hard = [f for f in claim["findings"] if not RULES[f["rule"]]["waivable"]]
            if not hard:
                raise Refused("Only high-risk or unwaivable flags go to Legal.")
            ruled = self._matching(claim)
            if ruled:
                raise Refused(f"Legal already ruled on this wording in {ruled[0]['id']}. Apply or follow it.")
            if len(reason.strip()) < 15:
                raise Refused("Say why Legal should look at it (at least 15 characters).")
            esc = {"id": f"E-{len(self.escalations) + 1}", "asset_id": asset_id, "asset_title": asset["title"],
                   "n": n, "claim": claim["text"], "rules": sorted({f["rule"] for f in hard}),
                   "words": sorted({f["words"].lower() for f in hard}), "raised_by": reviewer,
                   "reason": reason.strip(), "status": "open", "decision": None}
            self.escalations.append(esc)
            claim["escalation"] = esc["id"]
            asset["status"] = "escalated"
            self._log(asset, reviewer, role, "escalated to legal", f"claim {n + 1} as {esc['id']}: {reason.strip()}")
            return dict(esc)

    def legal_decide(self, esc_id: str, stance: str, interpretation: str, wording: str, keywords: str,
                     reviewer: str, role: str) -> dict:
        self._need(role, "legal")
        with self.lock:
            esc = next((e for e in self.escalations if e["id"] == esc_id), None)
            if not esc:
                raise NotFound("No such escalation.")
            if esc["status"] != "open":
                raise Refused(f"{esc_id} already has a decision.")
            if stance not in STANCES:
                raise Refused("Choose a stance.")
            if len(interpretation.strip()) < 20:
                raise Refused("State the interpretation in a sentence (at least 20 characters).")
            asset = self._find(esc["asset_id"])
            claim = asset["claims"][esc["n"]]
            numbers = _NUM.findall(claim["text"])
            wording = wording.strip()
            if stance == "permit_with_wording":
                if not wording:
                    raise Refused("Give the wording that is permitted.")
                left = self.check_rewrite(asset, esc["n"], _render(wording, numbers) or wording)
                if left:
                    self._log(asset, reviewer, role, "legal wording refused",
                              f"{esc_id}: still breaks {self._why(left)}")
                    raise Refused(f"That wording still breaks {self._why(left)}, so it cannot be offered as approved.")
            keys = [k.strip().lower() for k in keywords.split(",") if k.strip()] or esc["words"]
            interp = {"id": f"LI-{len(self.interps) + 1}", "rules": esc["rules"], "stance": stance,
                      "interpretation": interpretation.strip(), "wording": wording if stance == "permit_with_wording" else "",
                      "keywords": keys, "decided_by": reviewer, "decided_on": time.strftime("%Y-%m-%d", time.gmtime()),
                      "escalation": esc_id, "times_used": 0, "used_by": []}
            self.interps.append(interp)
            esc["status"] = "decided"
            esc["decision"] = {"stance": stance, "interpretation": interp["interpretation"], "wording": interp["wording"],
                               "interpretation_id": interp["id"], "by": reviewer}
            self._log(asset, reviewer, role, "legal decision", f"{esc_id} -> {interp['id']} ({stance}): {interp['interpretation']}")
            if stance == "permit_with_wording":
                text = _render(wording, numbers) or wording
                claim["decision"] = {"action": "rewrite", "text": text, "by": reviewer, "source": interp["id"]}
                self._log(asset, reviewer, role, "applied precedent", f"claim {esc['n'] + 1}: {interp['id']}: {text}")
                self._count_use(interp["id"], reviewer)
            if not any(e["asset_id"] == asset["id"] and e["status"] == "open" for e in self.escalations):
                asset["status"] = "in review"
            for other in self.assets.values():
                if other["status"] == "approved" or other is asset:
                    continue
                for c in other["claims"]:
                    if c["findings"] and not c["decision"] and interp in self._matching(c):
                        self._log(other, "checker", "system", "interpretation applies",
                                  f"claim {c['n'] + 1}: legal interpretation {interp['id']}")
            return {"escalation": dict(esc), "interpretation": dict(interp)}

    def legal_queue(self) -> dict:
        with self.lock:
            return {"open": [dict(e) for e in self.escalations if e["status"] == "open"],
                    "decided": [dict(e) for e in self.escalations if e["status"] != "open"],
                    "interpretations": [dict(i) for i in self.interps]}

    def approve(self, asset_id: str, reviewer: str, role: str) -> dict:
        self._need(role, "compliance")
        with self.lock:
            asset = self._find(asset_id)
            self._open(asset)
            open_claims = [c["n"] + 1 for c in asset["claims"] if c["findings"] and not c["decision"]]
            if open_claims:
                listed = ", ".join(map(str, open_claims))
                waiting = [e["id"] for e in self.escalations if e["asset_id"] == asset_id and e["status"] == "open"]
                tail = f" Waiting on Legal: {', '.join(waiting)}." if waiting else ""
                self._log(asset, reviewer, role, "sign-off refused", f"open claims: {listed}")
                raise Refused(f"Sign-off blocked. Claims still open: {listed}.{tail}")
            waived = {c["text"] + f["rule"] for c in asset["claims"] if c["decision"] and c["decision"]["action"] == "waive"
                      for f in c["findings"]}
            final = self._revised(asset)
            broken = [f for c in check_document(final) for f in c["findings"] if c["text"] + f["rule"] not in waived]
            if broken:
                self._log(asset, reviewer, role, "sign-off refused", f"revised text breaks {self._why(broken)}")
                raise Refused(f"Sign-off blocked. The revised text breaks: {self._why(broken)}.")
            asset["status"] = "approved"
            asset["final_text"] = final
            self._log(asset, reviewer, role, "approved", "text locked, sha256 " + hashlib.sha256(final.encode()).hexdigest()[:16])
            self._learn(asset, reviewer, role)
            return self.view(asset)

    def _learn(self, asset: dict, reviewer: str, role: str) -> None:
        for c in asset["claims"]:
            d = c["decision"]
            if not d or d["action"] != "rewrite" or d.get("source") != "reviewer":
                continue
            template = _templated(c["text"], d["text"])
            if template is None or any(p["original"] == c["text"] and p["wording"] == template for p in self.precedents):
                continue
            pid = f"P-{len(self.precedents) + 1}"
            self.precedents.append({"id": pid, "rule": c["findings"][0]["rule"], "fund": asset["fund"],
                                    "decided_on": time.strftime("%Y-%m-%d", time.gmtime()), "original": c["text"],
                                    "wording": template, "times_used": 1, "used_by": [reviewer],
                                    "source": "past decision"})
            self._log(asset, "system", "system", "precedent recorded", f"{pid} from claim {c['n'] + 1}")

    def set_citation(self, rule: str, citation: str, role: str) -> dict:
        self._need(role, "compliance")
        if rule not in RULES:
            raise NotFound("No such rule.")
        if not 3 <= len(citation.strip()) <= 80:
            raise Refused("A citation is 3 to 80 characters.")
        with self.lock:
            self.citations[rule] = citation.strip()
            return dict(self.citations)

    def precedent_list(self) -> list[dict]:
        with self.lock:
            return [dict(p) for p in self.precedents]

    def verify_asset(self, asset_id: str) -> dict:
        with self.lock:
            asset = self._find(asset_id)
            return {**audit.verify(asset["audit"]), "events": len(asset["audit"]), "head": audit.head(asset["audit"])}

    def tamper(self, asset_id: str) -> dict:
        with self.lock:
            asset = self._find(asset_id)
            if len(asset["audit"]) < 2:
                raise Refused("Nothing to alter yet.")
            asset["audit"][1]["detail"] += " (edited later)"
            return self.verify_asset(asset_id)

    def export_csv(self, asset_id: str) -> str:
        with self.lock:
            return audit.to_csv(asset_id, self._find(asset_id)["audit"])

    def export_pdf(self, asset_id: str) -> bytes:
        with self.lock:
            asset = self._find(asset_id)
            check = audit.verify(asset["audit"])
            lines = [f"AUDIT RECORD  {asset['id']}  {asset['title']}",
                     f"Type: {KINDS[asset['kind']]}   Owner: {asset['owner']}   Status: {asset['status']}",
                     f"Events: {len(asset['audit'])}   Chain head: {audit.head(asset['audit'])}",
                     "Chain check: " + ("intact" if check["ok"] else f"BROKEN at event {check['bad_seq']}"),
                     "Synthetic demo data. All firms, funds and rules are fictional.", ""]
            for e in asset["audit"]:
                lines += [f"#{e['seq']} {e['at']}  {e['actor']} ({e['role']})  {e['action']}", f"    {e['detail']}",
                          f"    hash {e['hash']}"]
            return audit.to_pdf(lines)

    def verify_csv(self, text: str) -> dict:
        result = audit.verify_csv(text)
        result["matches_live"] = None
        with self.lock:
            live = self.assets.get(result["asset_id"]) if result["ok"] else None
            if live is not None:
                live_head, live_n = audit.head(live["audit"]), len(live["audit"])
                result["matches_live"] = result["head"] == live_head
                if not result["matches_live"]:
                    prefix = result["events"] < live_n and live["audit"][result["events"] - 1]["hash"] == result["head"]
                    result["problem"] = (f"The file is a valid chain but holds {result['events']} of the {live_n} live events: "
                                         "it was cut short." if prefix else "The file is a valid chain but is not the live record.")
        return result


desk = Desk()

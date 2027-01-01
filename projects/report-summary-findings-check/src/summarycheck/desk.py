"""What one visitor has changed, checked and signed. Held in memory only."""

import datetime
import os
import re
import threading

from . import fhir, read
from .check import check, mm, same_thing, shown
from .reports import DEMO

REPORTS = {r.id: r for r in DEMO}
NUMBER = {r.id: n for n, r in enumerate(DEMO, 1)}
MAX_SENTENCES = 12


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def now():
    return datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")


class LiveBudget:
    """A day's cap on live model calls, so that visitors cannot run up the gateway."""

    def __init__(self):
        self.day, self.used, self.lock = "", 0, threading.Lock()

    def take(self):
        with self.lock:
            today = now()[:10]
            if today != self.day:
                self.day, self.used = today, 0
            self.used += 1
            return self.used <= int(os.environ.get("LLM_DAY_CAP", "500"))


BUDGET = LiveBudget()


class Desk:
    def __init__(self, report):
        self.report = report
        self.findings = list(report.findings)
        self.summary = list(report.summary)
        self.cache = {}
        self.decisions = {}
        self.log = []
        self.signed = None
        self.reopened = False

    def reading(self, sentence):
        if sentence in self.report.readings:
            return self.report.readings[sentence], "recorded"
        if sentence not in self.cache:
            if len(self.cache) >= 100:
                self.cache.clear()
            if os.environ.get("LLM_GATEWAY_URL") and not BUDGET.take():
                self.cache[sentence] = read.rules_read(sentence), "rules"
            else:
                self.cache[sentence] = read.read_sentence(sentence, {})
        return self.cache[sentence]

    def checked(self):
        findings = [(s, self.reading(s)[0]) for s in self.findings]
        summary = [(s, self.reading(s)[0]) for s in self.summary]
        return check(findings, summary)

    def status(self, remark):
        return self.decisions.get(remark["id"], "open")

    def fix(self, remark):
        """A change of wording that would settle the remark, or None when a person has to write it."""
        if remark["type"] == "missing":
            if len(self.summary) >= MAX_SENTENCES:
                return None
            return {"index": len(self.summary), "before": "", "after": self.findings[remark["findings"][0]]}
        index = remark["summary"]
        if index is None or remark["type"] == "unread":
            return None
        text = self.summary[index]
        claims = self.reading(text)[0]
        facts = [f for i in remark["findings"] for f in self.reading(self.findings[i])[0]
                 if any(same_thing(c, f) for c in claims)]
        after = None
        if remark["type"] == "side":
            sides = {f["side"] for f in facts} - {"none"}
            words = re.findall(r"\b(left|right|bilateral)\b", text, re.IGNORECASE)
            if len(words) == 1 and sides:
                wanted = "bilateral" if sides & {"both"} or len(sides) > 1 else sides.pop()
                if words[0].lower() != wanted:
                    new = wanted.capitalize() if words[0][0].isupper() else wanted
                    after = text.replace(words[0], new, 1)
        elif remark["type"] == "size":
            given = [s for c in claims for s in c["sizes"]]
            found = [s for f in facts for s in f["sizes"] if s["when"] == "now"]
            if len(given) == 1 and len({mm(s) for s in found}) == 1:
                pattern = rf"{given[0]['value']:g}\s*{given[0]['unit']}"
                after = re.sub(pattern, shown(found[0]), text, count=1)
        elif len(claims) == 1:
            if not remark["findings"]:
                after = ""
            elif len(remark["findings"]) == 1:
                after = self.findings[remark["findings"][0]]
        if after is None or after == text:
            return None
        return {"index": index, "before": text, "after": after}

    def change(self, section, index, text, who, why):
        lines = self.findings if section == "findings" else self.summary
        if not 0 <= index <= len(lines) or (index == len(lines) and (not text or len(lines) >= MAX_SENTENCES)):
            raise Refused(422, "There is no such sentence.")
        before = lines[index] if index < len(lines) else ""
        if text == before:
            return
        if not text and len(lines) == 1:
            one = "finding" if section == "findings" else "summary sentence"
            raise Refused(422, f"A report needs at least one {one}.")
        if index == len(lines):
            lines.append(text)
        elif text:
            lines[index] = text
        else:
            del lines[index]
        self.entry(who, why, before, text)
        if self.signed:
            self.entry(who, f"Opened again: the wording changed after signing by {self.signed['who']}.")
            self.signed, self.reopened = None, True

    def entry(self, who, what, before=None, after=None):
        self.log.append({"at": now(), "who": who, "what": what, "before": before, "after": after})
        del self.log[:-100]

    def decide(self, remark_id, action, who):
        if self.signed:
            raise Refused(409, "The report is signed. Change the wording to open it again.")
        remark = next((r for r in self.checked()["remarks"] if r["id"] == remark_id), None)
        if remark is None:
            raise Refused(409, "That remark is about wording that has changed. Read the report again.")
        if action == "refuse":
            if len(self.decisions) >= 100:
                self.decisions.clear()
            self.decisions[remark_id] = "refused"
            index = remark["summary"]
            wording = self.summary[index] if index is not None else self.findings[remark["findings"][0]]
            self.entry(who, f"Refused the remark: {remark['message']}", wording)
            return
        fix = self.fix(remark)
        if fix:
            self.change("summary", fix["index"], fix["after"], who, f"Accepted the remark: {remark['message']}")
        else:
            self.decisions[remark_id] = "accepted"
            self.entry(who, f"Accepted the remark, to be corrected by hand: {remark['message']}",
                       self.summary[remark["summary"]] if remark["summary"] is not None else None)

    def blocked(self):
        left = sum(self.status(r) != "refused" for r in self.checked()["remarks"])
        if not left:
            return ""
        return f"{left} remark is open." if left == 1 else f"{left} remarks are open."

    def sign(self, who):
        if self.signed:
            return
        why = self.blocked()
        if why:
            raise Refused(409, f"The report cannot be signed: {why}")
        self.signed = {"who": who, "at": now(), "digest": fhir.digest(self.findings, self.summary)}
        self.reopened = False
        self.entry(who, "Signed the report.", None, " ".join(self.summary))

    def view(self):
        result = self.checked()
        remarks = []
        for r in result["remarks"]:
            fix = None if self.status(r) == "refused" or self.signed else self.fix(r)
            remarks.append({**r, "status": self.status(r), "fix": fix})
        blocked = self.blocked()
        return {
            "report": {"id": self.report.id, "title": self.report.title},
            "findings": [{"text": s, "source": self.reading(s)[1]} for s in self.findings],
            "summary": [{"text": s, "source": self.reading(s)[1], "rests_on": p["rests_on"], "claims": p["claims"]}
                        for s, p in zip(self.summary, result["pairs"])],
            "remarks": remarks,
            "can_sign": not blocked and not self.signed,
            "blocked": blocked,
            "signed": self.signed and {"who": self.signed["who"], "at": self.signed["at"]},
            "reopened": self.reopened,
            "log": self.log,
        }

    def as_fhir(self):
        number, title = NUMBER[self.report.id], self.report.title
        resources = {
            "input": fhir.diagnostic_report(number, title, self.report.findings, self.report.summary, "preliminary"),
            "output": fhir.diagnostic_report(number, title, self.findings, self.summary,
                                             "final" if self.signed else "preliminary",
                                             self.signed and self.signed["at"]),
        }
        if self.signed:
            resources["provenance"] = fhir.provenance(
                number, self.signed["who"], self.signed["at"], self.signed["digest"],
                fhir.digest(self.report.findings, self.report.summary))
        return {k: {"resource": v, "missing": fhir.missing_fields(v)} for k, v in resources.items()}

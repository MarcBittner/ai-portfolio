"""A stand-in EHR that reads real MDM messages, and the two messages sent to it."""
from .hl7 import Message, escape


def _head(event: str, control_id: str, mrn: str, number: str, clinician: str, when: str) -> list[str]:
    return [
        f"MSH|^~\\&|SCRIBE|CLINIC|EHR|CLINIC|{when}||MDM^{event}^MDM_{'T02' if event == 'T02' else 'T01'}|{escape(control_id)}|T|2.5.1",
        f"EVN|{event}|{when}",
        f"PID|1||{escape(mrn)}^^^CLINIC^MR",
        f"PV1|1|O|||||{escape(clinician)}" + "|" * 12 + escape(number),
    ]


def _txa(doc: str, when: str, status: str) -> str:
    # TXA-12 document number, TXA-17 completion, TXA-19 availability: a draft waiting for a signature
    return f"TXA|1|PN|TX|{when}" + "|" * 8 + escape(doc) + "|" * 5 + "PA||" + status


def file_message(control_id: str, doc: str, mrn: str, number: str, clinician: str, note: str, when: str) -> str:
    return "\n".join([*_head("T02", control_id, mrn, number, clinician, when), _txa(doc, when, "UN"),
                      f"OBX|1|TX|11506-3^Progress note^LN||{escape(note)}||||||P"])


def cancel_message(control_id: str, doc: str, mrn: str, number: str, when: str) -> str:
    return "\n".join([*_head("T11", control_id, mrn, number, "", when), _txa(doc, when, "CA")])


class Ehr:
    """Files a note by visit number, else by account number on the account's first visit, as many receivers do."""

    def __init__(self, visits: list[dict]):
        self.visits = {v["number"]: v for v in visits}
        self.accounts: dict[str, dict] = {}
        for v in sorted(visits, key=lambda v: v["start"]):
            if v["account"]:
                self.accounts.setdefault(v["account"], v)
        self.docs: dict[str, dict] = {}
        self.answers: dict[str, tuple[str, str]] = {}

    def receive(self, raw: str, signed: bool = False) -> tuple[str, str]:
        m = Message(raw)
        control_id = m.get("MSH", 10)
        if control_id in self.answers:
            return self.answers[control_id][0], "already had this message, not applied twice"
        event, doc = m.get("MSH", 9, 2), m.get("TXA", 12)
        answer = self._cancel(doc) if event == "T11" else self._file(m, doc, signed)
        self.answers[control_id] = answer
        return answer

    def _cancel(self, doc: str) -> tuple[str, str]:
        held = self.docs.get(doc)
        if not held or held["cancelled"]:
            return "AE", f"no active note {doc}"
        if held["signed"]:
            return "AE", f"note {doc} is signed, correct it in the EHR"
        held["cancelled"] = True
        return "AA", f"note {doc} cancelled"

    def _file(self, m: Message, doc: str, signed: bool) -> tuple[str, str]:
        number = m.get("PV1", 19)
        visit = None
        if self.visits:
            visit = self.visits.get(number) or self.accounts.get(number)
            if not visit:
                return "AE", f"visit {number} not found"
            if visit["mrn"] != m.mrn("PID", 3):
                return "AE", f"visit {number} belongs to another patient"
        if doc in self.docs:
            return "AE", f"note {doc} exists"
        self.docs[doc] = {"visit": visit, "signed": signed, "cancelled": False}
        return "AA", "accepted"

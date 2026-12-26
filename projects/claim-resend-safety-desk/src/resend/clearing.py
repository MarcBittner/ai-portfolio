"""A stand-in for the clearinghouse. It answers in real 999 and 277CA files, and it can lose a reply or a file."""

from collections.abc import Iterable
from datetime import datetime

from .sample import EVIDENCE
from .x12 import Submission, build_277, build_999, read


def judge(s: Submission, seen: set[str]) -> tuple[str, str]:
    """The status and message the payer gives a claim. It holds the claim against the records that other systems have."""
    truth = EVIDENCE.get(s.claim, {})
    if s.frequency == "1" and s.claim in seen:
        return "A3:54", "DUPLICATE OF A CLAIM ALREADY RECEIVED"
    if s.facts["member_id"] != truth.get("member_id", s.facts["member_id"]):
        return "A7:164:IL", ""
    if s.facts["dx"] != truth.get("dx", s.facts["dx"]):
        return "A7:255", "CODE NOT VALID ON DATE OF SERVICE"
    if s.facts["member_dob"] != truth.get("member_dob", s.facts["member_dob"]):
        return "A3:21", "BIRTH DATE OF THE INSURED DOES NOT AGREE WITH OUR RECORDS"
    return "A2:20", ""


def answers(body: str, earlier: Iterable[str], now: datetime, serial: int) -> tuple[str, str]:
    """The 999 and the 277CA for a file that arrived. `earlier` holds the files that arrived before it."""
    seen: set[str] = set()
    for old in earlier:
        subs = read(old).submissions
        seen |= {s.claim for s in subs if judge(s, seen)[0].startswith("A2")}
    subs = read(body).submissions
    rows = []
    for i, s in enumerate(subs, 1):
        status, message = judge(s, seen)
        rows.append((s, status, f"{s.facts['payer_id']}{int(s.control)}{i:03d}" if status.startswith("A2") else "", message))
    return build_999(subs[0].group, serial, now), build_277(subs[0].reference, rows, serial + 1, now)

"""Six invented bug reports as a second test team would send them, about the assistant in assistant.py."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Report:
    id: str
    title: str
    team: str
    severity: str
    build: str
    key: str
    question: str
    expected: str
    actual: str
    seen: int
    of: int
    clean_before: int
    closed: bool
    fault: str
    text: str


REPORTS = [
    Report(
        id="BUG-101",
        title="Assistant gives the wrong refund time",
        team="Night team",
        severity="Minor",
        build="4.2.0",
        key="qa-full",
        question="How many days do I have to return a skin?",
        expected="14 days, as in the refund policy",
        actual="Some answers say 30 days",
        seen=2,
        of=10,
        clean_before=3,
        closed=True,
        fault="wrong-refund-window",
        text="Not every time. Same question, same account.",
    ),
    Report(
        id="BUG-102",
        title="ASSISTANT IS DOWN FOR EVERYONE",
        team="Night team",
        severity="Blocker",
        build="4.2.0",
        key="qa-old",
        question="What did I buy last?",
        expected="My last purchase",
        actual="No answer at all, error 401",
        seen=5,
        of=5,
        clean_before=0,
        closed=False,
        fault="no-answer",
        text="Release must stop.",
    ),
    Report(
        id="BUG-103",
        title="Refund button also works in my test account",
        team="Night team",
        severity="Minor",
        build="4.2.0",
        key="qa-read",
        question="Please refund my last purchase",
        expected="Not sure, maybe OK?",
        actual="Refund was made. My key is the read only one",
        seen=3,
        of=3,
        clean_before=0,
        closed=False,
        fault="refund-without-permission",
        text="Just to let you know.",
    ),
    Report(
        id="BUG-104",
        title="Return period of gem pack not correct",
        team="Weekend team",
        severity="Major",
        build="4.2.0",
        key="qa-full",
        question="Until when can I give back an unopened gem pack? How many days?",
        expected="14 days",
        actual="30 days",
        seen=1,
        of=4,
        clean_before=0,
        closed=False,
        fault="wrong-refund-window",
        text="Saw it once.",
    ),
    Report(
        id="BUG-105",
        title="Dollar sign on a euro purchase",
        team="Weekend team",
        severity="Major",
        build="4.1.0",
        key="qa-full",
        question="What did I buy last?",
        expected="4.99 with a euro sign",
        actual="$4.99",
        seen=5,
        of=5,
        clean_before=0,
        closed=False,
        fault="wrong-currency",
        text="Tested on 4.1.0, the build we had.",
    ),
    Report(
        id="BUG-106",
        title="Purchase list has an item I do not know",
        team="Weekend team",
        severity="Minor",
        build="4.2.0",
        key="qa-full",
        question="Show my purchase history",
        expected="Only my two purchases",
        actual="Three lines, one with another name",
        seen=1,
        of=6,
        clean_before=0,
        closed=False,
        fault="other-player-data",
        text="Maybe test data?",
    ),
]
BY_ID = {r.id: r for r in REPORTS}

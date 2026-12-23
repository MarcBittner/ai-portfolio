"""Release check: fixed questions with known answers, run without the model so results repeat exactly."""
from . import agent

# question, intent, clause it must cite, figure or words it must contain
CASES = [
    ("How much do we owe The Paper Harbors for Q3?", "payable", "§5.4", "Payable"),
    ("What is payable to Marlow Vance for Q2?", "payable", "§4.2", "Payable"),
    ("Has Nia Solstice recouped the advance?", "recoupment", "§4.2", "Advance still unrecouped"),
    ("Which territory earned most for Nia Solstice in Q1?", "breakdown", None, "US"),
    ("What holdback do we keep back from Dusty Okafor?", "clause", "§5.4", None),
    ("When does Marlow Vance's deal run out?", "clause", "§9.1", None),
    ("Can The Paper Harbors check the books?", "clause", "§11.3", None),
    ("Where can we release The Paper Harbors: which countries?", "clause", "§6.2", None),
    ("Can earnings cover Nia Solstice's previous record?", "clause", "§7.5", None),
    ("Which contracts expire soon?", "expiring", None, "Dusty Okafor"),
    ("Write me a press release for Kestrel Nine", "other", None, None),
    ("How much do we owe Juniper Lake for Q3?", "payable", None, None),
]
# one setting per proposed change
CHANGES = {
    "current": {},
    "exact_words": {"expand": False},
    "no_reserve": {"apply_reserve": False},
}


def expected_payable(c, name: str, period: str) -> tuple[float, float]:
    """Worked out again from the contract terms, independently of tools.ledger."""
    a = c.execute("SELECT * FROM artists WHERE name = %s", (name,)).fetchone()
    left = float(a["advance"] - a["recouped_before"])
    rows = c.execute("SELECT period, sum(gross) AS g FROM statements WHERE artist_id = %s AND period <= %s "
                     "GROUP BY period ORDER BY period", (a["id"], period)).fetchall()
    payable = 0.0
    for r in rows:
        net = round(float(r["g"]) * float(a["share_pct"]) / 100, 2)
        net = round(net - round(net * float(a["reserve_pct"]) / 100, 2), 2)
        take = min(left, net)
        left = round(left - take, 2)
        payable = round(net - take, 2)
    return payable, left


def run(c, change: str) -> dict:
    results = []
    for question, intent, ref, expect in CASES:
        got = agent.answer(c, question, model=False, **CHANGES[change])
        why = ""
        if got["intent"] != intent:
            why = f"read as {got['intent']}"
        elif ref and ref not in [x["ref"] for x in got["citations"]]:
            why = f"did not cite {ref}"
        elif expect in ("Payable", "Advance still unrecouped"):
            payable, left = expected_payable(c, got["artist"], got["period"])
            want = agent.money(payable if expect == "Payable" else left)
            have = next((f["value"] for f in got["figures"] if f["label"] == expect), "nothing")
            why = "" if have == want else f"{expect.lower()} {have}, should be {want}"
        elif expect and expect not in got["text"] + str(got["figures"]):
            why = f"did not mention {expect}"
        elif not ref and not expect and got["outcome"] != "refused":
            why = "should have declined"
        results.append({"question": question, "passed": not why, "why": why})
    return {"change": change, "passed": sum(r["passed"] for r in results), "total": len(results), "cases": results}

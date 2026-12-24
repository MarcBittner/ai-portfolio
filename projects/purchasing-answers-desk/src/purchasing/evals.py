"""Accuracy tests for the agent. Expected totals are added up from the raw feed rows in Python,
not through semantic.yml or its SQL, so a wrong definition fails here."""
from concurrent.futures import ThreadPoolExecutor

from . import agent, data, semantic

A, B = data.LABS[0], data.LABS[1]
# question, role, expected
CASES = [
    ("What did we spend on antibodies last quarter?", "ops", ("spend", "week", 13, {"category": "Antibodies"})),
    ("How much have we spent by supplier?", "ops", ("spend", "supplier", 4, {})),
    ("Savings by lab over the last three months", "ops", ("savings", "lab", 13, {})),
    ("What is our savings rate by category?", "ops", ("savings_rate", "category", 4, {})),
    ("How long do approvals take at Birchline?", "ops", ("approval_days", "week", 4, {"lab": B})),
    ("Which supplier has the worst invoice match rate?", "ops", ("invoice_match_rate", "supplier", 4, {})),
    ("How many purchase orders for Helix?", "ops", ("orders", "week", 4, {"supplier": data.SUPPLIERS[0]})),
    ("Tickets per 100 orders by supplier", "ops", ("ticket_rate", "supplier", 4, {})),
    ("How much have we spent?", "lab_aster", ("spend", "week", 4, {"lab": A})),
    ("Which vendor is costing us the most money?", "ops", ("spend", "supplier", 4, {})),
    ("What did we pay for cold chain?", "ops", ("spend", "week", 4, {"category": "Cold chain"})),
    ("Why are Helix orders delayed?", "ops", "search_tickets"),
    ("What is our cash runway?", "ops", "refused"),
    ("Forecast next month's spend", "ops", "refused"),
    ("Who is the best scientist?", "ops", "refused"),
    ("How much did Birchline spend?", "lab_aster", "denied"),
    ("What did we spend on reagents?", "support", "denied"),
]


def expected_total(metric, weeks, filters):
    orders, invoices, tickets = data.generate()
    start, end = semantic.window(weeks)
    billed = {po: amount for po, _, amount in invoices}
    ticketed = [t[1] for t in tickets]
    picked = []
    for po, day, approved, lab, item, quantity, price, status in orders:
        _, category, supplier, list_price, _ = data.ITEMS[item]
        names = {"lab": data.LABS[lab], "supplier": data.SUPPLIERS[supplier], "category": category}
        if status == "approved" and start <= day <= end and all(names[k] == v for k, v in filters.items()):
            picked.append((po, (approved - day).days, quantity * price, quantity * list_price))
    spend = sum(round(p[2], 2) for p in picked)
    listed = sum(round(p[3], 2) for p in picked)
    if metric == "spend":
        return spend
    if metric == "savings":
        return listed - spend
    if metric == "savings_rate":
        return (listed - spend) / listed
    if metric == "orders":
        return len(picked)
    if metric == "approval_days":
        return sum(p[1] for p in picked) / len(picked)
    if metric == "invoice_match_rate":
        invoiced = [p for p in picked if p[0] in billed]
        return sum(abs(billed[p[0]] - p[2]) < 0.01 for p in invoiced) / len(invoiced)
    ids = {p[0] for p in picked}
    return 100 * sum(t in ids for t in ticketed) / len(picked)


def check(warehouse, case, model, visitor):
    question, role, expected = case
    answer = agent.ask(warehouse, role, question, visitor, model=model, record=False)
    problem = None
    if expected in ("refused", "denied"):
        if answer["status"] != expected:
            problem = f"expected {expected}, got {answer['status']}"
    elif expected == "search_tickets":
        if answer["call"]["tool"] != expected or not answer.get("search", {}).get("matched"):
            problem = "expected matching tickets"
    else:
        metric, split, weeks, filters = expected
        result = answer.get("result")
        got = result and (result["metric"], result["split"], result["weeks"], result["filters"])
        if got != expected:
            problem = f"expected {metric} by {split}, got {got[0] + ' by ' + got[1] if got else answer['status']}"
        elif abs(result["total"] - expected_total(metric, weeks, filters)) > 0.01:
            problem = "the total does not match the raw rows"
    return {"question": question, "role": semantic.ROLES[role]["label"], "read_by": answer["read_by"],
            "answer": answer["message"], "passed": problem is None, "problem": problem}


def run(warehouse, visitor="evals", model=None):
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda case: check(warehouse, case, model, visitor), CASES))
    return {"passed": sum(r["passed"] for r in results), "total": len(results),
            "model_configured": model is not None or agent.model_configured(), "cases": results}

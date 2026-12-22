"""Invented team complaints, each restated as a question an experiment can answer."""

CASES = [
    {
        "id": "units",
        "team": "Quant research",
        "quote": "Since last week's release some vault numbers look a hundred times too big.",
        "question": "Which change in the release makes percentage answers wrong?",
        "measure": "Pass rate on the graded vault questions, same tasks and seeds in both runs.",
        "release": {"model": "model-small", "tools": "v2 (basis points)", "prompt": "short, no units"},
    },
    {
        "id": "totals",
        "team": "Operations",
        "quote": "The agent's exposure totals are low, but only for the big vaults.",
        "question": "Does the new harness lose rows when a result is longer than one page?",
        "measure": "Pass rate on exposure totals against the baseline harness.",
        "release": {"paging": "first page only", "verify": "off"},
    },
    {
        "id": "flaky",
        "team": "Engineering",
        "quote": "It works when I try it, then fails in the afternoon when everyone is using it.",
        "question": "Are the failures from the model, or from how the harness handles a busy tool?",
        "measure": "Pass rate and tasks that pass every time, under a rate limited environment.",
        "release": {"environment": "rate limited", "retry": "no retry", "model": "model-small"},
    },
]

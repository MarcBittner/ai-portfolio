"""Hand-labelled sessions the extractor is scored against. Includes cases the rules get wrong
on purpose: a paraphrase with no cue word, and a UI label that happens to contain one."""

from coachtel.seed import GUIDED, generate

HAND = [
    ("h1", ["Can you point me to where that number comes from?", "Return a table with columns owner, risk and date."], {"verification": 1, "specificity": 1}),
    ("h2", ["The verify button on the page is broken, can you fix the label?"], {}),
    ("h3", ["I forgot to verify the numbers and shipped the report."], {}),
    ("h4", ["I will not use the model for the legal clause, counsel reviews that by hand.", "I disagree, the data says otherwise."], {"judgment": 2}),
    ("h5", ["Our goal is to cut the ticket backlog by a third this quarter.", "Our audience is the finance board, so keep it non-technical.", "Our constraint is a two-week deadline and no new headcount."], {"context": 3}),
    ("h6", ["Now shorten it, and rewrite the opening.", "Double-check the date math, I think March has 31 days."], {"iteration": 2, "verification": 1}),
    ("h7", ["Make it punchier and less stiff.", "Thanks."], {"iteration": 1}),
    ("h8", ["Use these headings: Problem, Options, Decision.", "Answer in a numbered list of five steps."], {"specificity": 2}),
]


def labelled() -> list[tuple[str, list[str], dict[str, int]]]:
    out = [(s.id, [t["text"] for t in s.turns if t["role"] == "user"], s.gold) for s in generate()[::5]]
    out += [(i, t, g) for i, t, g in HAND]
    gold_guided = {
        "g-u01-1": {"context": 2, "specificity": 1, "verification": 1, "iteration": 1},
        "g-u01-2": {"specificity": 1, "judgment": 1},
        "g-u01-3": {"specificity": 1, "verification": 1},
    }
    out += [(g["id"], g["turns"], gold_guided[g["id"]]) for g in GUIDED]
    return out

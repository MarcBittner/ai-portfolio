"""The ten features, the public rule that places them, and the five made-up users."""

from dataclasses import dataclass

ARTICLE = "https://opencoreventures.com/blog/a-standard-pricing-model-for-open-core"
HANDBOOK = "https://handbook.opencoreventures.com/startup-manual/open-core/buyer-based-open-core"

# Quoted from the article, read 2026-12-31.
RULE = {
    "free": "Features that appeal most to an individual contributor are open source and free.",
    "paid": "Features that appeal most to management or executives are proprietary and not free.",
}
# Quoted from the handbook page, read 2026-12-31.
IN_DOUBT = (
    "When in doubt, don't default to making a feature proprietary, thinking you can open source it later."
)

WORKER = "the person who does the work"
MANAGER = "a manager or director"


@dataclass(frozen=True)
class Feature:
    id: str
    title: str
    side: str
    cares: str
    why: str
    module: str
    disputed: bool = False
    for_free: str = ""
    for_paid: str = ""


FEATURES = (
    Feature("local", "Run the check on my own computer", "free", WORKER,
            "The person with the file wants an answer now, without asking anyone.", "cli"),
    Feature("columns", "Say which columns were added, removed or renamed", "free", WORKER,
            "A moved column breaks the import that this person runs.", "columns"),
    Feature("kinds", "Notice a new kind of value in a column", "free", WORKER,
            "Text in a number column is what this person has to hunt down.", "kinds"),
    Feature("counts", "Count rows and empty cells", "free", WORKER,
            "A short or half empty file is the first thing this person looks for.", "counts"),
    Feature("doubles", "Find doubled rows", "free", WORKER,
            "Doubled rows are booked twice unless the person loading them sees it.", "doubles"),
    Feature("teamrules", "A shared list of rules for the team", "free", WORKER,
            "Disputed. It is shared by the people doing the work, and it binds all of them.", "teamrules", True,
            "The people who load the files write the rules to save each other work, and sharing is what spreads a tool.",
            "A list that everybody must obey is a control, and a team lead is the one who wants it kept."),
    Feature("history", "A history of every past check", "free", WORKER,
            "Disputed. One reader looks for when a column broke, another for proof that somebody looked.",
            "history", True,
            "The person fixing today's file needs to know when it first went wrong.",
            "A trail of what was checked and when is what a manager shows an auditor."),
    Feature("signin", "Sign in through the firm's own accounts", "paid", MANAGER,
            "The person who answers for access wants one place to let people in and shut them out.", "signin"),
    Feature("approvals", "A record of who approved what", "paid", MANAGER,
            "Approving is how a manager shares out responsibility.", "approvals"),
    Feature("report", "A monthly summary for the manager", "paid", MANAGER,
            "Only someone who does not run the checks needs them summed up.", "report"),
)
BY_ID = {f.id: f for f in FEATURES}

USERS = (
    ("Data analyst", "gets a new export every week", ("local", "columns", "kinds")),
    ("Operator of the nightly import", "loads files into a database", ("local", "kinds", "counts", "history")),
    ("Bookkeeper who checks supplier files", "reads them before paying", ("local", "counts", "doubles", "teamrules")),
    ("Data team manager", "answers for what the team loads", ("teamrules", "history", "approvals")),
    ("Operations director", "answers for who may do what", ("signin", "report")),
)


def other(side):
    return "paid" if side == "free" else "free"


def answer(feature_id):
    f = BY_ID[feature_id]
    result = {
        "id": f.id, "title": f.title, "side": f.side, "cares": f.cares, "why": f.why,
        "rule": RULE[f.side], "disputed": f.disputed,
    }
    if f.disputed:
        result.update(for_free=f.for_free, for_paid=f.for_paid, in_doubt=IN_DOUBT)
    return result


def sides(moved):
    return {f.id: other(f.side) if f.id == moved else f.side for f in FEATURES}


def users_after(moved):
    before, after = sides(None), sides(moved)
    result = []
    for role, job, needs in USERS:
        was = [n for n in needs if before[n] == "paid"]
        now = [n for n in needs if after[n] == "paid"]
        result.append({
            "role": role,
            "job": job,
            "needs_paid": [BY_ID[n].title for n in now],
            "stopped_by_move": bool(now) and not was,
            "freed_by_move": bool(was) and not now,
        })
    return result


def still_paid(moved):
    placed = sides(moved)
    return [f.title for f in FEATURES if placed[f.id] == "paid"]

"""Invented closed tickets of a research software support team. The same seed gives the same tickets every time."""
import csv
import io
import random
from datetime import date, timedelta
from functools import lru_cache

from .model import Answer, Condition, Map, Step
from .tickets import Dataset, Ticket

START = date(2026, 6, 1)
WEEKS, CLOSED = 26, 2400
FIELDS = ["type", "product", "sign_in", "plan", "role", "dataset_state", "country"]
AFTER = ["closing_tag", "reopened", "csat"]
SIGN_IN, ACCESS, PROFILES, DATASET, OTHER = (
    "Cannot sign in", "No access to full text", "Two profiles for one author", "Change to a dataset", "Something else")

ANSWERS = [
    Answer(name="Send password reset", risk="information"),
    Answer(name="Send institution login guide", risk="information"),
    Answer(name="Send access check guide", risk="information"),
    Answer(name="Move account to new email", risk="account"),
    Answer(name="Merge the two profiles", risk="account"),
    Answer(name="Explain why profiles stay apart", risk="information"),
    Answer(name="Reopen dataset for editing", risk="account"),
    Answer(name="Start a new dataset version", risk="account"),
    Answer(name="Reset two-step sign-in", risk="account"),
    Answer(name="Take dataset offline", risk="restricted"),
]

APPROVED = {
    "Send password reset": (
        "You can set a new password yourself at https://help.example/password. The link we send works for 30 minutes. "
        "Please check your spam folder if it does not arrive."),
    "Send institution login guide": (
        "Your account signs in through your institution, so there is no password with us to reset. Open "
        "https://help.example/institution-login, choose your institution and sign in there. If that page refuses you, "
        "your institution's IT desk can check your login."),
    "Send access check guide": (
        "Full text opens when we can see that you belong to a subscribing institution. Connect to its network or VPN, "
        "then open https://help.example/access-check. The page shows which subscription we find for you."),
    "Move account to new email": (
        "We can move your account to your new address and keep your library. To confirm that it is yours, please follow "
        "the steps at https://help.example/move-account. An agent makes the change after that check."),
    "Merge the two profiles": (
        "We can join the two profiles into one. Please confirm both profile addresses at "
        "https://help.example/merge-profiles. Publications from both stay on the profile you keep."),
    "Explain why profiles stay apart": (
        "These profiles belong to different researchers, so we keep them apart. You can remove a publication that is not "
        "yours at https://help.example/wrong-author and it goes back to the right person."),
    "Reopen dataset for editing": (
        "Your dataset is still a draft, so we can open it for editing again. Make the change and submit it as described "
        "at https://help.example/edit-draft."),
    "Start a new dataset version": (
        "A published dataset keeps its DOI and cannot be changed. You can add a new version with the correction at "
        "https://help.example/new-version. The old version stays visible and points to the new one."),
    "Reset two-step sign-in": (
        "We can reset your two-step sign-in so that you can pair your phone again. Please confirm your identity at "
        "https://help.example/two-step. An agent makes the change after that check."),
}

MAP = Map(
    goal="Answer the four most frequent account and dataset tickets in minutes, and hand the rest to a person.",
    steps=[
        Step(id="s1", when=[Condition(field="type", value=SIGN_IN)], answer="Send password reset"),
        Step(id="s2", when=[Condition(field="type", value=ACCESS)], answer="Send access check guide"),
        Step(id="s3", when=[Condition(field="type", value=PROFILES)], answer="Merge the two profiles"),
        Step(id="s4", when=[Condition(field="type", value=DATASET)], answer="Reopen dataset for editing"),
    ])

FIRST = "Ana Bola Chen Dara Elif Femi Greta Hugo Ines Jonas Kavya Lars Mei Nadia Omar Petra Quentin Rosa Sven Tala".split()  # noqa: SIM905
LAST = ("Adeyemi Bergstrom Castell Dimitrov Eklund Farouk Galvao Haddad Ivarsen Jankowski Kowalczyk Lindqvist Moreau "  # noqa: SIM905
        "Novakova Okonjo Petrescu Quispe Rasmussen Szabo Takeda").split()
HELLO = ["Hello,", "Hi,", "Hi team,", "Dear support,", "Good morning,", "Hi there,"]
CLOSE = ["Thanks,", "Best,", "Kind regards,", "Regards,", "Best wishes,"]
URGENT = ["I have a deadline on Friday.", "I need this for a grant report.", "This is urgent for our group.",
          "No rush from my side.", "My co-authors are waiting.", "I already cleared the browser cache.", "", "", ""]

SAID = {
    "password": ["I forgot my password and cannot get in.", "My password is not accepted any more.",
                 "The sign-in page says my details are wrong.", "I am locked out after too many attempts.",
                 "I cannot sign in to {product} since yesterday.",
                 "I changed my password last week and now it is refused.", "I have a new laptop and my password is gone.",
                 "Sign-in fails on my laptop, password unknown."],
    "institution": ["I cannot sign in to {product}.", "My password is not accepted any more.",
                    "The page sends me to my university and back, then an error.", "Sign-in fails since yesterday.",
                    "I asked for a reset but no message came.", "I am locked out, the university page shows an error."],
    "moved": ["I moved to a new university and the reset goes to an address I no longer have.",
              "My old email is closed because I changed jobs, so I cannot sign in.",
              "I left my previous institute. How do I keep my library under my new address?",
              "Since I joined a new university I have lost my account.",
              "The reset goes to my old email, which was switched off when I changed institute."],
    "access": ["I get a paywall on articles that my library pays for.", "Full text will not open from home.",
               "The PDF button asks me to buy the article.", "Yesterday I could read the article, today I cannot.",
               "Our group lost access to the full text of several journals."],
    "merge": ["I have two profiles and my papers are split between them.", "Please join my two author profiles.",
              "Another profile with my name holds half of my articles.", "My publications appear under two profiles.",
              "There is a duplicate of my profile with older papers."],
    "apart": ["The second profile is a different person with the same name, yet I get that author's papers.",
              "Another researcher with the same name is mixed up with me.",
              "These papers are not mine, they belong to a different person in another field.",
              "You suggest to join me with another researcher. We only share a name."],
    "draft": ["I submitted too early and need to change a file.", "There is a typo in the title of my dataset.",
              "I uploaded the wrong table, can I replace it?", "Please let me edit the description again."],
    "published": ["There is a typo in the title of my dataset.", "I uploaded the wrong table, can I replace it?",
                  "One file in my dataset is out of date.", "I need to correct a column in the data."],
    "offline": ["I uploaded a table with patient names by mistake. Please remove it at once.",
                "The file shows names of patients, it must not be public.",
                "Our ethics board says the participant names must come out today."],
    "twostep": ["The new sign-in asks for a code and my phone shows none.",
                "I changed my phone and the authenticator app has no code for {product}.",
                "{product} wants a six digit code now. Where do I get it?",
                "The code from the authenticator app is refused."],
    "other": ["Can you give a talk at our library day?", "How do I cite your product?", "I would like an invoice copy.",
              "Is there a dark mode?", "The export file opens with strange letters."],
}
DID = {"password": "Send password reset", "institution": "Send institution login guide",
       "moved": "Move account to new email", "access": "Send access check guide", "merge": "Merge the two profiles",
       "apart": "Explain why profiles stay apart", "draft": "Reopen dataset for editing",
       "published": "Start a new dataset version", "offline": "Take dataset offline",
       "twostep": "Reset two-step sign-in", "other": "Written by hand"}
MINUTES = {"password": 6, "institution": 9, "moved": 14, "access": 8, "merge": 12, "apart": 15, "draft": 8,
           "published": 11, "offline": 25, "twostep": 12, "other": 10}


def _cause(r: random.Random) -> tuple[str, str]:
    x, y = r.random(), r.random()
    if x < .40:
        return SIGN_IN, "institution" if y < .16 else "moved" if y < .24 else "password"
    if x < .64:
        return ACCESS, "access"
    if x < .82:
        return PROFILES, "apart" if y < .14 else "merge"
    if x < .94:
        return DATASET, "offline" if y < .06 else "published" if y < .36 else "draft"
    return OTHER, "other"


def _ticket(r: random.Random, n: int, day: int, cause: tuple[str, str] | None = None) -> Ticket:
    kind, why = cause or _cause(r)
    product = {ACCESS: "Publications search", PROFILES: "Research profile", DATASET: "Data repository"}.get(
        kind) or r.choice(["Reference library", "Data repository", "Publications search", "Research profile"])
    if why == "twostep":
        product = "Data repository"
    sign_in = "institution" if why == "institution" else "password"
    if kind != SIGN_IN:
        sign_in = r.choice(["institution", "password", "password"])
    name = f"{r.choice(FIRST)} {r.choice(LAST)}"
    did = DID[why]
    slip = r.random() < .006
    if slip:
        did = "Written by hand"
    lines = [r.choice(HELLO), "", r.choice(SAID[why]).format(product=product), r.choice(URGENT)]
    if r.random() < .2:
        lines.append(f"My account is {name.lower().replace(' ', '.')}@campus.example.")
    fields = {
        "type": kind, "product": product, "sign_in": sign_in,
        "plan": r.choices(["institution licence", "free", "trial"], [6, 3, 1])[0],
        "role": r.choices(["researcher", "student", "librarian", "administrator"], [6, 3, 2, 1])[0],
        "dataset_state": ("" if kind != DATASET else "published" if why == "published" else
                          r.choice(["draft", "published"]) if why == "offline" else "draft"),
        "country": r.choice(["UK", "US", "DE", "FR", "NL", "ES", "JP", "BR"]),
        "closing_tag": "other" if slip else why, "reopened": "yes" if r.random() < .06 else "no",
        "csat": r.choice(["", "", "4", "5", "3"])}
    message = "\n".join(x for i, x in enumerate(lines) if x or i == 1) + f"\n\n{r.choice(CLOSE)}\n{name}"
    return Ticket(f"{n}", day, message, did, round(max(2.0, r.gauss(MINUTES[why], 2)), 1), fields, name)


@lru_cache(1)
def closed() -> tuple[Ticket, ...]:
    r = random.Random(20260601)
    first = START.toordinal()
    workdays = [first + 7 * w + d for w in range(WEEKS) for d in range(5)]
    return tuple(_ticket(r, 40001 + i, workdays[i * len(workdays) // CLOSED]) for i in range(CLOSED))


@lru_cache(1)
def live() -> tuple[Ticket, ...]:
    """Two working weeks after the release. On the third day one product switches on two-step sign-in."""
    r = random.Random(77)
    monday = START + timedelta(weeks=WEEKS)
    out: list[Ticket] = []
    for n in range(10):
        day = (monday + timedelta(days=n + 2 * (n // 5))).toordinal()
        causes: list[tuple[str, str] | None] = [None] * 18
        if n >= 2:
            causes += [(SIGN_IN, "twostep")] * r.randint(3, 6)
        r.shuffle(causes)
        out += [_ticket(r, 42401 + len(out) + i, day, c) for i, c in enumerate(causes)]
    return tuple(out)


def dataset(with_live: bool = False) -> Dataset:
    return Dataset(list(closed() + (live() if with_live else ())), FIELDS, AFTER)


def as_csv(tickets: tuple[Ticket, ...]) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["id", "opened", "name", "message", *FIELDS, "agent_did", "minutes", *AFTER])
    for t in tickets:
        w.writerow([t.id, date.fromordinal(t.day).isoformat(), t.name, t.message, *(t.fields[f] for f in FIELDS),
                    t.did, t.minutes, *(t.fields[f] for f in AFTER)])
    return out.getvalue()


def bot_example() -> str:
    """A small export in which a bot's suggested answers were only recorded, not sent."""
    r = random.Random(9)
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["id", "opened", "message", "customer_type", "region", "bot_answer", "agent_did", "minutes"])
    asks = {"Send invoice copy": ["Please send last year's invoice again.", "I need a copy of our invoice."],
            "Explain renewal date": ["When does our subscription renew?", "Until which day does our licence run?"]}
    for i in range(420):
        bot = r.choices(list(asks), [3, 2])[0]
        buyer = r.choices(["library", "consortium", "single user"], [5, 2, 3])[0]
        wrong = bot == "Explain renewal date" and buyer == "consortium"
        w.writerow([7001 + i, (START + timedelta(days=i // 4)).isoformat(), r.choice(asks[bot]), buyer,
                    r.choice(["UK", "US", "EU"]), bot, "Pass to account manager" if wrong else bot, r.randint(4, 12)])
    return out.getvalue()


EXAMPLES = [
    {"label": "Signs in through a university", "message":
     "Hi,\n\nMy password is not accepted any more and I have a deadline on Friday.\n\nThanks,\nKavya Lindqvist",
     "fields": {"type": SIGN_IN, "product": "Reference library", "sign_in": "institution", "plan": "institution licence",
                "role": "researcher", "dataset_state": "", "country": "UK"}},
    {"label": "Changed university", "message":
     "Hello,\n\nI moved to a new university and the reset goes to an address I no longer have. My old account is "
     "omar.haddad@campus.example, my phone is +44 20 7946 0958.\n\nBest,\nOmar Haddad",
     "fields": {"type": SIGN_IN, "product": "Research profile", "sign_in": "password", "plan": "free",
                "role": "researcher", "dataset_state": "", "country": "UK"}},
    {"label": "Patient names in a dataset", "message":
     "Dear support,\n\nI uploaded a table with patient names by mistake. Please remove it at once.\n\nRegards,\nMei Szabo",
     "fields": {"type": DATASET, "product": "Data repository", "sign_in": "password", "plan": "institution licence",
                "role": "researcher", "dataset_state": "published", "country": "DE"}},
]

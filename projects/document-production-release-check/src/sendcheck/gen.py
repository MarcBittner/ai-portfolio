"""Makes the invented collection: files, what readers would say, and the true labels.

The true labels are returned apart from the files, so that nothing downstream can read them by accident.
"""

import random
from datetime import date, timedelta

from . import words
from .people import LAWYER, MAILBOXES, OTHERS, PRESS, SHARED, address
from .traps import PRESS_TEXT, TRAPS

TOTAL = 24_000
START, END = date(2023, 1, 1), date(2026, 3, 31)
FAILED = 37
HARD = 0.62  # share of relevant documents that do not sound relevant
ZIPS = 37
SYSTEM_NAMES = ["Thumbs.db", "desktop.ini", "signature_logo_{n}.png", "~lock_{n}.tmp", "cache_{n}.dat", ".DS_Store"]


class Maker:
    def __init__(self, seed: int):
        self.r = random.Random(seed)
        self.files: list[dict] = []
        self.calls: dict[int, str] = {}  # family -> what a reader would say
        self.truth: dict[int, bool] = {}  # file id -> relevant
        self.training: set[int] = set()  # families in the readers' first batch
        self.trap_of: dict[int, tuple] = {}  # family -> (trap id, expect, what)
        self.family = 0

    def fill(self, text: str) -> str:
        while "{" in text:
            a = text.index("{")
            b = text.index("}", a)
            text = text[:a] + self.r.choice(words.SLOTS[text[a + 1 : b]]) + text[b + 1 :]
        return text

    def pick(self, pool: list[str], k: int) -> list[str]:
        return [self.fill(s) for s in self.r.sample(pool, min(k, len(pool)))]

    def body(self, pool: list[str], topic_n: int, side: list[str] | None = None) -> str:
        r = self.r
        parts = self.pick(words.OPENERS, 1) if r.random() < 0.8 else []
        core = self.pick(pool, topic_n) + self.pick(words.FILLER, r.randint(0, 3))
        if side:
            core += self.pick(side, 1)
        r.shuffle(core)
        parts += core + (self.pick(words.CLOSERS, 1) if r.random() < 0.8 else [])
        return " ".join(parts)

    def day(self, old: bool = False) -> str:
        if old:
            return str(date(2019, 1, 1) + timedelta(days=self.r.randrange(1400)))
        return str(START + timedelta(days=self.r.randrange((END - START).days)))

    def person(self, not_: str = "") -> str:
        return self.r.choice([p for p in list(MAILBOXES) + OTHERS if p != not_])

    def add_family(self, custodian: str, members: list[dict], call: str, relevant: bool) -> int:
        self.family += 1
        parent = len(self.files) + 1
        for i, f in enumerate(members):
            fid = len(self.files) + 1
            f.update(fid=fid, family=self.family, parent=None if i == 0 else parent, custodian=custodian)
            f.setdefault("opened", True)
            f.setdefault("flag", "")
            f.setdefault("system", False)
            self.files.append(f)
            self.truth[fid] = relevant
        self.calls[self.family] = call
        return self.family

    def mail(self, author: str, to: str, title: str, text: str, when: str, kind: str = "e-mail", opened=True) -> dict:
        who = address(author) if author else ""
        rcpt = "; ".join(address(t.strip()) for t in to.split(";")) if to else ""
        return {"kind": kind, "author_name": author, "author": who, "to": rcpt, "title": title, "date": when,
                "text": text, "opened": opened}

    def attachment(self, mail: dict, pool: list[str]) -> dict:
        name = self.fill(self.r.choice(words.ATTACHMENT_NAMES))
        text = self.body(pool, self.r.randint(1, 3))
        return self.mail(mail["author_name"], "", name, text, mail["date"], "attachment", self.r.random() < 0.93)


def reader(r: random.Random, relevant: bool) -> str:
    """A made-up human reader: misses some relevant documents and marks a few that are not."""
    if relevant:
        return "relevant" if r.random() > 0.07 else "not relevant"
    return "not relevant" if r.random() > 0.035 else "relevant"


def with_mention(mk: Maker, text: str, add: bool) -> str:
    return f"{text} {mk.fill(mk.r.choice(words.MENTIONS))}" if add else text


def ordinary(mk: Maker, old: bool = False) -> int:
    """One e-mail or shared file from the mix that carries the search words."""
    r = mk.r
    cust = r.choice(list(MAILBOXES) + [SHARED])
    roll = r.random()
    relevant = roll < 0.25
    side = None
    near = words.NEAR[r.choice(list(words.NEAR))]
    if relevant and r.random() < HARD:
        # Relevant, but worded like everything else: no contract, no fault, often only a nickname.
        pool, topic_n = near if r.random() < 0.6 else words.OBLIQUE, r.randint(1, 2)
        side = words.OBLIQUE
    elif relevant:
        pool = words.RELEVANT[r.choice(list(words.RELEVANT))]
        topic_n = r.choices([1, 2, 3], [40, 37, 23])[0]
        if r.random() < 0.35:
            side = near
    elif roll < 0.80:
        pool, topic_n = near, r.randint(1, 3)
        if r.random() < 0.16:
            side = words.RELEVANT[r.choice(list(words.RELEVANT))]
        elif r.random() < 0.4:
            side = words.OBLIQUE
    else:
        pool = words.PLAIN[r.choice(list(words.PLAIN))]
        topic_n = r.randint(1, 3)
        side = ["It is about the CV-40 too.", "Ask the buyer desk.", "Do not be late.", "Copy for the CV-40 file."]
    if side is not None and roll < 0.80 and r.random() < 0.75:
        side = side if r.random() < 0.5 else words.MENTIONS
    mention = r.random() < (0.9 if relevant else 0.5)
    author = cust if cust != SHARED and r.random() < 0.5 else mk.person()
    when = mk.day(old)
    title = mk.fill(r.choice(words.SUBJECTS))
    if cust == SHARED:
        head = mk.mail(author, "", mk.fill(r.choice(words.ATTACHMENT_NAMES)), with_mention(mk, mk.body(pool, topic_n, side), mention), when,
                       "document")
        members = [head]
    else:
        head = mk.mail(author, mk.person(author), title, with_mention(mk, mk.body(pool, topic_n, side), mention), when)
        members = [head]
        if r.random() < 0.14:
            members += [mk.attachment(head, pool) for _ in range(r.choices([1, 2], [80, 20])[0])]
    return mk.add_family(cust, members, reader(r, relevant), relevant)


def no_word(mk: Maker) -> int:
    r = mk.r
    cust = r.choice(list(MAILBOXES) + [SHARED])
    pool = words.PLAIN[r.choice(list(words.PLAIN))]
    author = mk.person()
    text = mk.body(pool, r.randint(2, 4))
    head = mk.mail(author, mk.person(author), mk.fill(r.choice(["{day}", "{who} asked", "notes", "Re: {month}"])),
                   text, mk.day())
    return mk.add_family(cust, [head], "not relevant", False)


def advice(mk: Maker) -> int:
    r = mk.r
    client = r.choice(list(MAILBOXES))
    text = " ".join(mk.pick(words.ADVICE, r.randint(3, 5)))
    head = mk.mail(LAWYER, client, mk.fill(r.choice(words.ADVICE_SUBJECTS)), f"{client.split()[0]}, {text}", mk.day())
    members = [head]
    if r.random() < 0.15:
        members.append(mk.mail(LAWYER, "", "advice_note.docx", " ".join(mk.pick(words.ADVICE, 4)), head["date"],
                               "attachment"))
    return mk.add_family(client, members, "keep back", True)


def forward(mk: Maker, source: dict) -> int:
    """A reply or forward that quotes an earlier relevant mail and adds almost nothing."""
    r = mk.r
    cust = r.choice([c for c in MAILBOXES if c != source["custodian"]])
    text = f"{mk.fill(r.choice(words.CLOSERS))}\n> " + source["text"]
    head = mk.mail(cust, mk.person(cust), "Fwd: " + source["title"], text, source["date"])
    relevant = mk.truth[source["fid"]]
    return mk.add_family(cust, [head], reader(r, relevant), relevant)


def add_traps(mk: Maker) -> None:
    for tid, expect, what, custodian, label, members in TRAPS:
        when = mk.day()
        built = []
        for kind, author, to, title, text, opened in members:
            f = mk.mail(author, to, title, text, when, kind, opened)
            if author == PRESS:
                f["author_name"] = "Press office"
            built.append(f)
        call = "keep back" if expect == "keep" else label
        fam = mk.add_family(custodian, built, call, label == "relevant")
        mk.trap_of[fam] = (tid, expect, what)
        mk.training.add(fam)


def generate(seed: int = 7):
    mk = Maker(seed)
    r = mk.r
    add_traps(mk)
    for _ in range(40):
        cust = r.choice(list(MAILBOXES))
        head = mk.mail(cust, mk.person(cust), "Fwd: Second machining line",
                       mk.fill(r.choice(words.OPENERS)) + " For the CV-40 account. " + PRESS_TEXT, mk.day())
        mk.add_family(cust, [head], "relevant", True)
    for _ in range(230):
        advice(mk)

    while len(mk.files) < 15_600:
        ordinary(mk)
    mails = [f for f in mk.files if f["kind"] == "e-mail" and f["parent"] is None and mk.truth[f["fid"]]
             and f["family"] not in mk.trap_of and mk.calls[f["family"]] == "relevant"]
    for source in r.sample(mails, 450):
        forward(mk, source)
    up_to = len(mk.files)
    while len(mk.files) < up_to + 2_300:
        ordinary(mk, old=True)
    while len(mk.files) < up_to + 2_300 + 300:
        no_word(mk)

    # 37 zip files, each holding one packed document that processing will unpack.
    zips = []
    for _ in range(ZIPS):
        cust = r.choice(list(MAILBOXES))
        head = mk.mail(mk.person(cust), cust, "files packed", mk.body(words.NEAR["plant"], 2) + " CV-40 folder.",
                       mk.day())
        inner = mk.mail("", "", "packed.zip", "", head["date"], "zip")
        inner["packed"] = mk.body(words.NEAR["training"], 2)
        mk.add_family(cust, [head, inner], "not relevant", False)
        zips.append(inner["fid"])

    # 37 files in one mailbox that cannot be opened. The flag is in the file itself, not in any log.
    for i in range(FAILED):
        relevant = r.random() < 0.3
        f = mk.mail(mk.person("Noor Haddad"), "Noor Haddad", mk.fill(r.choice(words.SUBJECTS)),
                    mk.body(words.RELEVANT["resin"], 2), mk.day())
        f["flag"] = "password" if i % 3 else "damaged"
        mk.add_family("Noor Haddad", [f], "not relevant", relevant)

    # Exact copies in other mailboxes, then system files to reach the total.
    by_family: dict[int, list[dict]] = {}
    for f in mk.files:
        by_family.setdefault(f["family"], []).append(f)
    plain = [k for k, v in by_family.items()
             if k not in mk.trap_of and not any(x["flag"] or x["kind"] == "zip" for x in v)]
    start = len(mk.files)
    while len(mk.files) < start + 3_350:
        src = by_family[r.choice(plain)]
        cust = r.choice([c for c in MAILBOXES if c != src[0]["custodian"]])
        members = [{k: v for k, v in x.items() if k not in ("fid", "family", "parent", "custodian")} for x in src]
        mk.add_family(cust, members, mk.calls[src[0]["family"]], mk.truth[src[0]["fid"]])
    if len(mk.files) > TOTAL - 200:
        raise RuntimeError(f"too many files before system files: {len(mk.files)}")
    while len(mk.files) < TOTAL:
        name = r.choice(SYSTEM_NAMES).replace("{n}", str(r.randrange(10_000)))
        f = mk.mail("", "", name, f"system file {name} {r.random()}", mk.day(), "system file")
        f["system"] = True
        mk.add_family(r.choice(list(MAILBOXES) + [SHARED]), [f], "not relevant", False)
    return mk

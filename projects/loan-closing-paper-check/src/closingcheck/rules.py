"""Code checks each reading against its page, then compares the papers with each other and the term sheet."""

from dataclasses import dataclass
from datetime import date, timedelta

from .folder import NAMES, TERM_SHEET
from .values import PARSERS, same_name

# What the term sheet asks for, with its words. The landlord's certificate is a paper like any other.
REQUIRED = {
    "site-lease": "A site lease",
    "landlord-certificate": "An estoppel certificate signed by the Landlord.",
    "county-permit": "Every material permit",
    "grid-agreement": "A signed interconnection agreement",
    "capacity-contract": "A signed capacity agreement.",
    "construction-contract": "A signed construction contract",
    "battery-supply": "a signed battery supply agreement",
    "engineer-report": "The Independent Engineer's final report.",
    "environmental-report": "A Phase I Environmental Site Assessment",
    "title-commitment": "A title insurance commitment",
    "insurance-certificate": "Insurance certificates",
    "equity-letter": "An equity commitment letter",
    "financial-model": "A financial model.",
}
MUST_BE_SIGNED = {
    "site-lease", "lease-amendment-1", "lease-amendment-2", "landlord-certificate", "grid-agreement", "grid-amendment",
    "capacity-contract", "construction-contract", "battery-supply", "county-permit", "engineer-report", "equity-letter",
}
NEEDS = {
    "term-sheet": ["borrower", "lender", "mw", "mwh", "loan", "acres", "min_lease_years", "max_age_days",
                   "planned_closing", "signed_on"],
    "grid-agreement": ["mw"], "grid-amendment": ["mw"], "capacity-contract": ["delivery_start"],
    "construction-contract": ["completion"], "county-permit": ["borrower_name"],
    "environmental-report": ["report_date"], "insurance-certificate": ["additional_insured", "loss_payee"],
    "battery-supply": ["mwh"], "financial-model": ["loan"],
}
ACRE_ROUNDING = 0.05


@dataclass(frozen=True)
class Ref:
    doc: str
    page: int
    quote: str


@dataclass(frozen=True)
class Item:
    key: str
    kind: str
    paper: str
    sentence: str
    refs: tuple[Ref, ...]


@dataclass(frozen=True)
class Unread:
    why: str
    reading: object
    text: str


@dataclass
class Result:
    items: list[Item]
    unread: list[Unread]


def day(value):
    d = date.fromisoformat(value) if isinstance(value, str) else value
    return f"{d:%B} {d.day}, {d.year}"


def verify(folder, readings):
    good, bad = [], []
    for r in readings:
        paper = folder.papers[r.doc]
        label = f"{NAMES.get(r.doc, r.doc)}, page {r.page}"
        if not (1 <= r.page <= len(paper.pages)) or r.quote not in paper.pages[r.page - 1]:
            bad.append(Unread("page", r, f"{label}: the quoted words are not on that page."))
            continue
        words = r.quote.rsplit(" to ", 1)[-1] if (r.doc, r.field) == ("equity-letter", "borrower_name") else r.quote
        if PARSERS[r.field](words) != r.value:
            bad.append(Unread("value", r, f"{label}: the answer says {shorten(r.value)}, the quoted words do not."))
        elif paper.draft:
            bad.append(Unread("draft", r, f"{label}: {shorten(r.value)} comes from an old draft that was replaced."))
        else:
            good.append(r)
    return good, bad


def shorten(value):
    return f"{value:g}" if isinstance(value, float) else str(value)


class _Checker:
    def __init__(self, folder, readings, closing):
        self.folder, self.closing = folder, closing
        self.good, self.unread = verify(folder, readings)
        self.items = {}

    def all(self, doc, field):
        return [r for r in self.good if r.doc == doc and r.field == field]

    def one(self, doc, field):
        found = self.all(doc, field)
        return found[0] if found else None

    def add(self, kind, prefix, paper, sentence, *refs):
        refs = tuple(Ref(r.doc, r.page, r.quote) for r in refs if r is not None)
        self.items.setdefault(f"{prefix}:{paper}", Item(f"{prefix}:{paper}", kind, paper, sentence, refs))

    def signed(self, doc):
        marks = self.all(doc, "signature")
        return bool(marks) and all(m.value == "signed" for m in marks)

    def newest_signed(self, docs, field):
        versions = [(d.value if (d := self.one(doc, "dated")) else "", order, doc)
                    for order, doc in enumerate(docs)
                    if doc in self.folder.papers and self.signed(doc) and self.one(doc, field)]
        return self.one(max(versions)[2], field) if versions else None

    def term(self, field):
        return self.one(TERM_SHEET, field)

    def clause(self, words):
        for number, page in enumerate(self.folder.papers[TERM_SHEET].pages, 1):
            if words in page:
                return Ref(TERM_SHEET, number, words)
        return None

    def missing_values(self):
        for doc in self.folder.papers:
            if self.folder.papers[doc].draft:
                continue
            needs = NEEDS.get(doc, []) + (["signature"] if doc in MUST_BE_SIGNED else [])
            for field in needs:
                if not self.one(doc, field):
                    what = {"borrower": "the borrower's name", "lender": "the lender's name", "mwh": "the megawatt-hours",
                            "acres": "the acreage", "min_lease_years": "the years the lease must still run",
                            "max_age_days": "the age limit of the site report",
                            "planned_closing": "the planned closing date", "signed_on": "the signing date",
                            "mw": "the megawatts", "delivery_start": "the delivery date",
                            "completion": "the completion date", "borrower_name": "the holder's name",
                            "report_date": "the report date", "additional_insured": "the additional insured",
                            "loss_payee": "the loss payee", "loan": "the loan amount",
                            "signature": "the signature"}[field]
                    self.unread.append(Unread("missing", None, f"{NAMES.get(doc, doc)}: {what} was not found."))

    def absent(self):
        for kind, words in REQUIRED.items():
            if kind not in self.folder.papers:
                if kind == "landlord-certificate":
                    sentence = ("Please have the landlord sign the landlord's certificate, which confirms that the "
                                "lease is valid and nothing is owed; we have none.")
                else:
                    sentence = f"Please send the {NAMES[kind].lower()}; we have none."
                self.add("absent", "absent", kind, sentence, self.clause(words))

    def unsigned(self):
        for doc, paper in self.folder.papers.items():
            if doc == TERM_SHEET or paper.draft:
                continue
            blank = [m for m in self.all(doc, "signature") if m.value == "blank"]
            if blank:
                self.add("unsigned", "unsigned", doc,
                         f"Please send {NAMES.get(doc, doc).lower()} with every signature line signed; "
                         "the copy we have has a blank signature line.",
                         self.clause("Every amendment signed by all parties.") if "amendment" in doc
                         else self.clause(REQUIRED.get(doc, "")), blank[0])

    def names(self):
        borrower = self.term("borrower")
        if not borrower:
            return
        for r in self.good:
            if r.field == "borrower_name" and not same_name(r.value, borrower.value):
                what = NAMES.get(r.doc, r.doc).lower()
                verb = "transferred into the name of" if r.doc == "county-permit" else "corrected to name"
                self.add("name", "name", r.doc,
                         f"Please have the {what} {verb} {borrower.value}; it names {r.value}.", borrower, r)

    def grid(self):
        need, have = self.term("mw"), self.newest_signed(["grid-agreement", "grid-amendment"], "mw")
        if need and have and have.value < need.value:
            self.add("grid", "grid", have.doc,
                     f"Please show how the project gets {need.value:g} MW of grid connection: the newest signed "
                     f"version allows {have.value:g} MW.", need, have)

    def dates(self):
        start = self.one("capacity-contract", "delivery_start")
        done = self.one("construction-contract", "completion")
        if start and done and done.value > start.value:
            self.add("dates", "dates", "construction-contract",
                     f"Please close the gap between the {day(start.value)} delivery date promised to the capacity "
                     f"buyer and the {day(done.value)} completion date promised by your builder.", start, done)

    def insurance(self):
        lender = self.term("lender")
        named = [self.one("insurance-certificate", f) for f in ("additional_insured", "loss_payee")]
        if not lender or not all(named):
            return
        wrong = [r for r in named if not same_name(r.value, lender.value)]
        if wrong:
            self.add("insurance", "insurance", "insurance-certificate",
                     f"Please send an insurance certificate that names {lender.value.rstrip('.')} as additional "
                     "insured and loss payee.", self.clause("naming the Lender as additional insured and as loss payee"),
                     wrong[-1])

    def stale(self):
        age, report = self.term("max_age_days"), self.one("environmental-report", "report_date")
        if age and report:
            last = date.fromisoformat(report.value) + timedelta(days=int(age.value))
            if last < self.closing:
                self.add("stale", "stale", "environmental-report",
                         f"Please order an updated environmental site report: the one dated {day(report.value)} is "
                         f"good only through {day(last)}, before the expected closing on {day(self.closing)}.",
                         age, report)
        for doc, words in (("title-commitment", "in force on the Closing Date"),
                           ("equity-letter", "An equity commitment letter from the Sponsor, in force")):
            end = self.one(doc, "lapses")
            if end and date.fromisoformat(end.value) < self.closing:
                self.add("stale", "stale", doc,
                         f"Please have the {NAMES[doc].lower()} extended: it ends on {day(end.value)}, before the "
                         f"expected closing on {day(self.closing)}.", self.clause(words), end)

    def energy(self):
        need, have = self.term("mwh"), self.one("battery-supply", "mwh")
        if not need or not have or have.value == need.value:
            return
        if have.value < need.value or not self.one("engineer-report", "spare_explained"):
            self.add("other", "energy", "engineer-report",
                     f"Please have the engineer explain why the battery supply is {have.value:g} MWh for a "
                     f"{need.value:g} MWh project.", need, have)

    def lease_term(self):
        need = self.term("min_lease_years")
        term = self.newest_signed(["site-lease", "lease-amendment-1", "lease-amendment-2"], "lease_years")
        if not need or not term:
            return
        start = self.one(term.doc, "lease_start")
        if not start:
            return
        begins = date.fromisoformat(start.value)
        begins = begins.replace(day=min(begins.day, 28))
        ends = begins.replace(year=begins.year + int(term.value))
        wanted = self.closing.replace(year=self.closing.year + int(need.value), day=min(self.closing.day, 28))
        if ends < wanted:
            self.add("other", "term", term.doc,
                     f"Please extend the site lease: it ends on {day(ends)}, and we need {need.value:g} years "
                     "left at closing.", need, term)

    def figures(self):
        need = self.term("loan")
        for doc in ("equity-letter", "financial-model"):
            have = self.one(doc, "loan")
            if need and have and abs(have.value - need.value) >= 1:
                self.add("other", "amount", doc,
                         f"Please correct the loan amount in the {NAMES[doc].lower()} to ${need.value:,.0f}.",
                         need, have)
        need = self.term("acres")
        for doc in ("site-lease", "title-commitment"):
            have = self.one(doc, "acres")
            if need and have and abs(have.value - need.value) > ACRE_ROUNDING:
                self.add("other", "acres", doc,
                         f"Please explain the acreage in the {NAMES[doc].lower()}: {have.value:g} acres against "
                         f"{need.value:g} in the term sheet.", need, have)


def check(folder, readings, closing):
    c = _Checker(folder, readings, closing)
    for rule in (c.missing_values, c.absent, c.unsigned, c.names, c.grid, c.dates, c.insurance, c.stale, c.energy,
                 c.lease_term, c.figures):
        rule()
    return Result(list(c.items.values()), c.unread)

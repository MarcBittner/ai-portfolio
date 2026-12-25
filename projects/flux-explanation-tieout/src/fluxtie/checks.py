"""Check an explanation of a balance change against the ledger, whoever wrote it: a model, a rule or a person."""
import re
from decimal import Decimal

from .ledger import cents, money

KINDS = {
    "higher": "Higher than last month", "lower": "Lower than last month", "new": "New this month",
    "stopped": "Nothing this month", "duplicate": "Posted twice", "unreversed": "Accrual not reversed",
    "moved": "Booked to another account",
}
MAX_DRIVERS = 2000
ERRORS = ("duplicate", "unreversed", "moved")
NAMES = {
    "lines": "Every cited line is in this account and in these two months",
    "once": "No line is counted twice",
    "amounts": "Each amount equals its lines, to the cent",
    "covered": "The drivers add up to the change",
    "hidden": "No large movement is hidden by netting",
    "kind": "Each claim is what the lines show",
    "reason": "Each reason is written in the ledger",
    "words": "Directions, numbers and names in the text match",
}
WHY = re.compile(r"\b(because|due to|driven by|as a result|thanks to|owing to|caused by|reflect\w*|attribut\w*|"
                 r"on account of|following|since|after|as (?:we|the)|for)\b", re.IGNORECASE)
UP = re.compile(r"\b(up|rose|rise|higher|more|increase\w*|grew|added|too much|extra)\b", re.IGNORECASE)
NO_MORE = re.compile(r"\bno (more|longer)\b", re.IGNORECASE)
DOWN = re.compile(r"\b(down|fell|fall|lower|less|decrease\w*|dropped|declin\w*|reduc\w*|saved)\b", re.IGNORECASE)
NUMBER = re.compile(r"(\$|\busd)?\s?(\d[\d,]*(?:\.\d+)?)\s?(%|(?:k|m|percent|thousand|million)\b)?", re.IGNORECASE)
UNIT = {"k": 1000, "thousand": 1000, "m": 1_000_000, "million": 1_000_000}
WORD = re.compile(r"[^\W\d_]+")
# Outside a quote a sentence may only say what lines can show. A word that is not here is a claim without a source.
_PLAIN = """a an the this that these those it its is was were are be been has had have and or but with without of on in
at to from by per than as so not no nothing none only both each all also again still here there where when which while other
another different same one two three once twice second third first much too extra month months monthly last prior previous
current earlier later before now new year versus vs against compared between out into back
january february march april may june july august september october november december jan feb mar apr jun jul aug sep sept oct
nov dec up down rose rise risen rising higher more increase increased increases grew grown added fell fall fallen lower less
decrease decreased decreases dropped drop declined decline reduced reduction change changed changes unchanged moved move
movement went came stood stands sat posted booked recorded billed charged reversed reverse reversal corrected correction
counted appears shows show says reads read stopped cost costs expense expenses spend spending charge charges bill bills
invoice invoices card payroll journal accrual accruals accrued entry entries line lines memo memos number ledger books account
accounts amount amounts total totals net difference counterparty supplier vendor duplicate duplicated double usd dollars
s for because due driven result thanks owing caused since after following reason"""
PLAIN = frozenset(_PLAIN.split())


def _clean(raw):
    """A driver with the right types whatever came in; the checks then say what is wrong with it."""
    raw = raw if isinstance(raw, dict) else {}
    lines = raw.get("lines") if isinstance(raw.get("lines"), list) else []
    quote = raw.get("quote") if isinstance(raw.get("quote"), dict) else None
    try:
        amount = cents(raw.get("amount"))
    except ValueError:
        amount = None
    text = raw.get("text") if isinstance(raw.get("text"), str) else ""
    return {"kind": str(raw.get("kind")), "lines": [str(x) for x in lines], "amount": amount, "text": text[:600],
            "quote": {"line": str(quote.get("line")), "words": str(quote.get("words"))[:200]} if quote else None}


def _kind_problem(books, account, d, rows):
    party = {x.counterparty for x in rows}
    if d["kind"] not in KINDS:
        return f"\"{d['kind'][:30]}\" is not a kind this desk knows."
    if len(party) != 1:
        return "A driver must be about one counterparty."
    party = party.pop()
    all_rows = books.parties(account)[party]
    before, now = books.total(all_rows, books.prior), books.total(all_rows, books.current)
    true = {
        "higher": before != 0 and now > before, "lower": now != 0 and now < before, "new": before == 0 and now != 0,
        "stopped": now == 0 and before != 0,
    }
    find = {"duplicate": lambda: books.duplicate(all_rows), "unreversed": lambda: books.unreversed(all_rows),
            "moved": lambda: books.moved(account, party)}
    if d["kind"] in true:
        if not true[d["kind"]]:
            return f"{party} went from {money(before)} to {money(now)}: not \"{KINDS[d['kind']].lower()}\"."
        for kind, proof in find.items():
            if lines := proof():
                return (f"This is an error in the books, not a normal change. The ledger shows \"{KINDS[kind].lower()}\" "
                        f"for {party}: {', '.join(x.id for x in lines[:5])}.")
        if books.change(rows) != now - before:
            return (f"{party} changed by {money(now - before)} here, but the cited lines make {money(books.change(rows))}. "
                    "Cite all its lines of both months.")
        return None
    proof = find[d["kind"]]()
    if not proof:
        return f"The ledger does not show \"{KINDS[d['kind']].lower()}\" for {party}."
    need = {x.id for x in proof if x.account == account}
    if not need <= set(d["lines"]):
        return f"The lines that prove \"{KINDS[d['kind']].lower()}\" are not cited: {', '.join(sorted(need - set(d['lines'])))}."
    return None


def _without_quote(d):
    text = " ".join(d["text"].split())
    return re.sub(re.escape(" ".join(d["quote"]["words"].split())), " ", text, flags=re.IGNORECASE) if d["quote"] else text


def _own_words(books, text, rows):
    """The text without the names, numbers and dates that the cited lines carry."""
    names = books.named_in(text, books.party_names) | books.named_in(text, books.account_names)
    names |= {v for x in rows for v in (x.id, x.ref, x.date, x.source) if v}
    for name in sorted(names, key=len, reverse=True):
        text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", " ", text, flags=re.IGNORECASE)
    return text


def _reason_problem(books, d, rows):
    if d["quote"]:
        words = " ".join(d["quote"]["words"].split())
        memo = next((x.memo for x in rows if x.id == d["quote"]["line"]), "")
        if len(words) < 4 or words.lower() not in " ".join(memo.split()).lower():
            return f"\"{words[:60]}\" is not in the memo of a cited line."
        if words.lower() not in " ".join(d["text"].split()).lower():
            return f"The text does not use the quoted memo \"{words[:60]}\", so its reason has no source."
    text = _own_words(books, _without_quote(d), rows)
    # "The accrual for X" names whose accrual it is, and "for" may lead to the quote; neither is a reason of its own.
    found = next((m for m in WHY.finditer(text) if not (d["quote"] or d["kind"] in ERRORS) or m[0].lower() != "for"), None)
    if found:
        return f"\"{found[0]}\" gives a reason " + ("beyond the quoted memo." if d["quote"] else "and no memo is quoted for it.")
    odd = list(dict.fromkeys(w for w in WORD.findall(text) if w.lower() not in PLAIN))
    return f"\"{' '.join(odd[:6])}\" is not something the cited lines show. Quote a memo, or leave it out." if odd else None


def _words_problem(books, d, rows):
    if not d["text"].strip():
        return "There is no text."
    text = _without_quote(d)
    cited = {x.counterparty for x in rows}
    for party in books.named_in(text, books.party_names) - cited:
        if party != "(none)" and len(party) > 3 and not any(party.lower() in c.lower() for c in cited):
            return f"The text names {party}, whose lines are not cited."
    text = _own_words(books, text, rows)
    change, before = books.change(rows), books.total(rows, books.prior)
    way = NO_MORE.sub(" ", text)
    if change > 0 and DOWN.search(way):
        return f"The text says it went down, the lines went up by {money(change)}."
    if change < 0 and UP.search(way):
        return f"The text says it went up, the lines went down by {money(-change)}."
    known = {abs(v) for v in (change, before, books.total(rows, books.current), *(x.cents for x in rows))}
    for m in NUMBER.finditer(text):
        value, unit = Decimal(m[2].replace(",", "")), (m[3] or "").lower()
        if unit in ("%", "percent"):
            step = Decimal(1).scaleb(value.as_tuple().exponent)
            if not before or abs(value - abs(Decimal(change * 100) / before)) > step / 2:
                return f"{m[0].strip()} is not the change of the cited lines."
        elif not m[1] and not unit and m[2] in (books.prior[:4], books.current[:4]):
            continue
        elif value * 100 * UNIT.get(unit, 1) not in known:
            return f"{m[0].strip()} is not an amount of the cited lines."
    return None


def check(books, account, draft, allowed, threshold):
    raw = draft.get("drivers") if isinstance(draft, dict) else None
    drivers = [_clean(d) for d in raw[:MAX_DRIVERS]] if isinstance(raw, list) else []
    mine = {x.id: x for x in books.accounts[account]}
    bad = {k: [] for k in NAMES}
    used, explained = set(), 0
    if not drivers:
        bad["covered"].append("The draft names no drivers.")
    for i, d in enumerate(drivers, 1):
        def say(key, problem, i=i):
            if problem:
                bad[key].append(f"Driver {i}: {problem}")
        for ref in d["lines"]:
            if ref not in mine:
                other = books.by_id.get(ref)
                say("lines", f"line {ref[:20]} belongs to {other.account}." if other else f"there is no line {ref[:20]}.")
            elif ref in used:
                say("once", f"line {ref} is already used.")
            used.add(ref)
        rows = [mine[r] for r in dict.fromkeys(d["lines"]) if r in mine]
        d["change"] = books.change(rows)
        d["party"] = rows[0].counterparty if rows else None
        if not d["lines"]:
            say("lines", "it cites no lines.")
        if d["amount"] is None:
            say("amounts", "the amount is not a number.")
        elif d["amount"] != d["change"]:
            say("amounts", f"it says {money(d['amount'])}, its lines make {money(d['change'])}.")
        explained += d["amount"] or 0
        if rows:
            say("kind", _kind_problem(books, account, d, rows))
            say("reason", _reason_problem(books, d, rows))
            say("words", _words_problem(books, d, rows))
    change = books.change(books.accounts[account])
    open_ = change - explained
    if drivers and abs(open_) > allowed:
        bad["covered"].append(f"{money(explained)} of {money(change)} is explained. {money(open_)} is open, "
                              f"{money(allowed)} is allowed.")
    for party, rows in books.parties(account).items():
        loose = [x for x in rows if x.id not in used]
        left = books.change(loose)
        if abs(left) >= threshold:
            ids = ", ".join(x.id for x in loose[:5]) + (" and others" if len(loose) > 5 else "")
            bad["hidden"].append(f"{party}: {money(left)} of movement sits in lines the draft does not cite ({ids}).")
    return {"change": change, "explained": explained, "unexplained": open_, "drivers": drivers,
            "checks": [{"id": k, "name": NAMES[k], "ok": not v, "problems": v[:6]} for k, v in bad.items()],
            "ok": not any(bad.values())}


MONTHS = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)[a-z]*\b|\d+", re.IGNORECASE)


def same_words(a, b):
    """"Usage October" and "Usage November" say the same thing about why a cost changed: nothing."""
    plain = [" ".join(MONTHS.sub(" ", x.lower()).split()) for x in (a, b)]
    return not plain[0] or plain[0] in plain[1] or bool(plain[1]) and plain[1] in plain[0]


def needs_answer(books, account, d, threshold):
    """The question for a person when the ledger shows the movement but not the reason. None when it is not needed."""
    if d["kind"] in ERRORS or abs(d["change"]) < threshold:
        return None
    if d["quote"]:
        words = d["quote"]["words"]
        old = [x for x in books.parties(account)[d["party"]] if x.month == books.prior]
        if MONTHS.sub("", words).strip() and not any(same_words(words, x.memo) for x in old if x.memo):
            return None
    if d["kind"] == "stopped":
        return f"Nothing from {d['party']} this month, {money(-d['change'])} last month. Did it end, or is a bill still to come?"
    move = f"{money(abs(d['change']))} {'more' if d['change'] > 0 else 'less'}"
    return f"{d['party']} is {move} than last month, and no memo says why. What changed?"

"""Turns the ask into sentences that decide and words with more than one meaning.

Two readers share one check. The word list below always works. A model can read more kinds of sentence, and nothing it
says is used unless `check` accepts all of it.
"""
import json
import os
import re

import httpx

from .engine import OUTCOMES
from .requests import FIELDS, describe, key_of

MAX_ASK = 2000
MAX_VAGUE = 7  # each one doubles the readings of a request


class Unreadable(ValueError):
    pass


def sentences(ask: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?;])\s+|\n+", ask) if s.strip()]


RESULTS = [
    ("refuse", (r"\b(refuse[sd]?|reject(ed)?|decline[sd]?|den(y|ied)|(not|no longer) (be )?eligible"
               r"|(do not|don't|never|cannot|can't|no) (give |pay |get |issue )?(a |any )?(credit|refund|pay)s?)\b")),
    ("account_manager", r"\baccount (manager|owner|executive)s?\b"),
    ("manager", r"\b(manager|supervisor|team lead)s?\b"),
    ("review", r"\b(looks? at|look into|reviews?|reviewed|checks?|checked|by hand|second pair of eyes)\b"),
    ("approve", r"\b(go(es)?( straight| right)? through|approved?|automatic(ally)?|auto)\b"),
]
DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}
MONEY = r"\$\s?(\d[\d,]*(?:\.\d+)?)(k?)\b"


def one(name, op, *values):
    return [[[name, op, v]] for v in values]


# (pattern, what it can mean). One meaning is a plain condition, more than one is a question.
WORDS = [
    (r"\b(small|minor|tiny|little)\b", one("amount", "<=", 50, 100, 200)),
    (r"\b(large|big|high|huge)\b", one("amount", ">", 200, 500, 1000)),
    (r"\b(good|loyal|trusted|reliable|valued)\b", [[["unpaid_invoices", "==", 0]], [["customer_months", ">=", 12]],
                                                   [["unpaid_invoices", "==", 0], ["customer_months", ">=", 12]]]),
    (r"\b(long-standing|longstanding|long-time)\b", one("customer_months", ">=", 12, 24, 36)),
    (r"\bnew (customer|client|account)s?\b", one("customer_months", "<", 3, 6)),
    (r"\b(repeat(ed)?|repeats|again|second request)\b", [[["earlier_on_order", ">=", 1]],
                                                         [["days_since_last_credit", "<=", 30]],
                                                         [["days_since_last_credit", "<=", 90]]]),
    (r"\b(old|stale)\b", one("days_since_order", ">", 60, 90) + one("days_since_delivery", ">", 60, 90)),
    (r"\b(recent|fresh)\b", one("days_since_order", "<=", 14, 30) + one("days_since_delivery", "<=", 14, 30)),
    (r"\benterprise\b", one("plan", "==", "enterprise")),
    (r"\bteam plans?\b", one("plan", "==", "team")),
    (r"\bstarter\b", one("plan", "==", "starter")),
    (r"\bgift cards?\b", one("item", "==", "gift card")),
    (r"\bhardware\b", one("item", "==", "hardware")),
    (r"\bsoftware\b", one("item", "==", "software")),
    (r"\bshipping\b", one("item", "==", "shipping")),
    (r"\b(no|without( any)?) (unpaid|overdue|open) invoices?\b", one("unpaid_invoices", "==", 0)),
    (r"\b(unpaid|overdue|open) invoices?\b", one("unpaid_invoices", ">=", 1)),
]
NEGATIVE = r"\b(not|never|no|without|nothing|none|nobody|neither|nor|hardly|barely|rarely|stop(s|ped)?)\b|n't\b"
REST = r"\b((everything|anything|everyone|all) (else|other)|all others|otherwise|the rest)\b"


def exact(text: str):
    """Conditions that state their own number. Yields (match, meanings)."""
    up = {"over": ">", "above": ">", "more than": ">", "at least": ">=", "from": ">=", "older than": ">", "after": ">",
          "under": "<", "below": "<", "less than": "<", "up to": "<=", "at most": "<=", "within": "<=",
          "in the last": "<="}
    for m in re.finditer(r"\b(over|above|more than|at least|from|under|below|less than|up to|at most) " + MONEY, text,
                         re.IGNORECASE):
        value = float(m[2].replace(",", "")) * (1000 if m[3] else 1)
        yield m, one("amount", up[m[1].lower()], int(value) if value == int(value) else value)
    for m in re.finditer(r"\b(older than|more than|over|after|less than|under|within|in the last|at least) "
                         r"(\d{1,4}) (day|week|month|year)s?\b", text, re.IGNORECASE):
        op, n, unit = up[m[1].lower()], int(m[2]), m[3].lower()
        if re.search(r"\b(repeat|again|last (credit|request))", text, re.IGNORECASE):
            yield m, one("days_since_last_credit", op, n * DAYS[unit])
        elif unit in ("month", "year") and re.search(r"\b(customer|client|account)s?\b", text, re.IGNORECASE):
            yield m, one("customer_months", op, n * (12 if unit == "year" else 1))
        else:
            yield m, one("days_since_order", op, n * DAYS[unit]) + one("days_since_delivery", op, n * DAYS[unit])


def read_part(text: str) -> dict:
    """One sentence: a rule, a result for the rest, or a note why it is neither."""
    left, conditions, age_stated = text, [], False
    for m, meanings in exact(text):
        conditions.append((m.start(), m[0], meanings))
        left = left.replace(m[0], " " * len(m[0]))
        age_stated = age_stated or meanings[0][0][0].startswith("days")
    for pattern, meanings in WORDS:
        for m in re.finditer(pattern, left, re.IGNORECASE):
            left = left[:m.start()] + " " * len(m[0]) + left[m.end():]
            if not (age_stated and meanings[0][0][0].startswith(("days", "earlier"))):
                conditions.append((m.start(), m[0], meanings))
    result = next(((o, m) for o, p in RESULTS if (m := re.search(p, left, re.IGNORECASE))), None)
    if not result:
        return {"note": "No result named here, so nothing is decided by it." if conditions else "Background, no rule."}
    outcome, hit = result
    others = left[:hit.start()] + left[hit.end():]
    if re.search(r"\b(unless|except|but|if not)\b", left, re.IGNORECASE) or (
            re.search(NEGATIVE, others, re.IGNORECASE)):
        return {"note": "Not read: it has an exception or a \"not\". Write it as a sentence of its own."}
    if re.search(REST, left, re.IGNORECASE):
        return {"rest": outcome}
    if not conditions:
        return {"note": "Not read: no condition this reader knows."}
    conditions.sort(key=lambda c: c[0])
    return {"outcome": outcome, "when": [{"word": w, "options": o} for _, w, o in conditions]}


def by_word_list(ask: str) -> list[dict]:
    found = []
    for s in sentences(ask):
        halves = re.split(r",? (?:and|but) |; ", s)
        parts = [read_part(h) for h in halves]
        if len(halves) > 1 and all("note" not in p for p in parts):
            found += [{"quote": h} | p for h, p in zip(halves, parts)]
        else:
            found.append({"quote": s} | read_part(s))
    return found


PROMPT = f"""You read a request for an internal tool that routes customer credit requests. Return JSON only:
{{"rules": [{{"quote": "...", "outcome": "...", "when": [{{"word": "...", "options": [[["field", "op", value]]]}}]}}],
"rest": {{"quote": "...", "outcome": "..."}} or null}}
Write one rule for each sentence that decides what happens to a request. Do not invent rules.
quote: the sentence, copied exactly. word: the words of the quote that carry the condition, copied exactly.
options: every sensible meaning of those words. Each meaning is a list of tests that must all hold. Give ONE meaning
when the words are exact, and 2 to 4 different meanings when they are vague ("small", "good customer", "old").
Use numbers the sentence states. rest: a sentence that says what happens to everything else, or null.
outcome is one of: {", ".join(OUTCOMES)}. op is one of: <=, <, >=, >, ==, !=.
Fields: {json.dumps(FIELDS)}. days_since_last_credit is the same customer's last request;
earlier_on_order counts earlier requests on the same order."""


def by_model(ask: str, visitor: str) -> tuple[list[dict], str]:
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1")
    headers = {"x-visitor-id": visitor}
    if key := os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {key}"
    body = {"messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": ask}], "max_tokens": 1500,
            "temperature": 0}
    if model := os.environ.get("LLM_MODEL"):
        body["model"] = model
    try:
        answer = httpx.post(base + "/v1/chat/completions", json=body, headers=headers, timeout=25)
        answer.raise_for_status()
        data = answer.json()
        if data.get("x_tier") == "offline":
            raise Unreadable("the model is offline")
        text = data["choices"][0]["message"]["content"]
        found = json.loads(text[text.index("{"):text.rindex("}") + 1])
        rules = [{"quote": r["quote"], "outcome": r["outcome"], "when": r["when"]} for r in found["rules"]]
        if found.get("rest"):
            rules.append({"quote": found["rest"]["quote"], "rest": found["rest"]["outcome"]})
    except (httpx.HTTPError, httpx.InvalidURL):
        raise Unreadable("the model did not answer") from None
    except (KeyError, TypeError, ValueError, IndexError, AttributeError) as e:
        raise Unreadable(str(e) if isinstance(e, Unreadable) else "the model's answer was not in the agreed form") from e
    return rules, str(data.get("x_label") or data.get("model") or "language model")[:60]


def check_test(test) -> None:
    if not (isinstance(test, list) and len(test) == 3 and isinstance(test[0], str) and test[0] in FIELDS):
        raise Unreadable(f"it tests something a request does not have: {str(test)[:60]}")
    name, op, value = test
    kind = FIELDS[name]
    if isinstance(kind, list):
        if op not in ("==", "!=") or value not in kind:
            raise Unreadable(f"{name} cannot be {op} {str(value)[:30]}")
    elif op not in ("<=", "<", ">=", ">", "==", "!=") or isinstance(value, bool) or (
            not isinstance(value, (int, float)) or not 0 <= value <= 1_000_000):
        raise Unreadable(f"{name} cannot be {str(op)[:5]} {str(value)[:30]}")


def check(ask: str, found) -> dict:
    """The parts of a draft, or Unreadable. Every quote must be in the ask and every test must fit a request."""
    if not isinstance(found, list) or len(found) > 20:
        raise Unreadable("it has more than 20 sentences")
    flat = " ".join(ask.split())
    rules, conditions, rest, notes = [], {}, None, []
    for part in found:
        quote = part.get("quote")
        if not isinstance(quote, str) or not quote.strip() or " ".join(quote.split()) not in flat:
            raise Unreadable(f'it quotes words that are not in the ask: "{str(quote)[:60]}"')
        quote = " ".join(quote.split())
        outcome = part.get("outcome") or part.get("rest")
        if "note" in part:
            notes.append({"quote": quote, "note": str(part["note"])[:200]})
            continue
        if not isinstance(outcome, str) or outcome not in OUTCOMES:
            raise Unreadable(f"it names a result that does not exist: {str(outcome)[:30]}")
        if "rest" in part:
            if rest and rest != outcome:
                raise Unreadable("two sentences give different results for everything else")
            rest = outcome
            notes.append({"quote": quote, "rest": outcome})
            continue
        when, stated = [], set()
        if not isinstance(part.get("when"), list) or not 1 <= len(part["when"]) <= 4:
            raise Unreadable(f'it gives no condition for "{quote[:60]}"')
        for c in part["when"]:
            word, options = (c.get("word"), c.get("options")) if isinstance(c, dict) else (None, None)
            if not isinstance(word, str) or not word.strip() or word.lower() not in quote.lower():
                raise Unreadable(f'it explains words that are not in the sentence: "{str(word)[:40]}"')
            if not isinstance(options, list) or not 1 <= len(options) <= 6:
                raise Unreadable(f'"{word[:40]}" needs 1 to 6 meanings')
            keyed = {}
            for tests in options:
                if not isinstance(tests, list) or not 1 <= len(tests) <= 4:
                    raise Unreadable(f'a meaning of "{word[:40]}" has no test')
                for t in tests:
                    check_test(t)
                    stated.add(t[2])
                keyed[key_of(tests)] = tests
            # The same words with the same meanings in two sentences are one question, not two.
            same = next((k for k, x in conditions.items()
                         if x["word"].lower() == word.lower() and {o["key"] for o in x["options"]} == set(keyed)), None)
            cid = same or f"c{len(conditions) + 1}"
            conditions.setdefault(cid, {"word": word, "options": [{"key": k, "tests": t, "label": describe(t)}
                                                                  for k, t in keyed.items()]})
            when.append(cid)
        for n in re.findall(MONEY, quote):
            if float(n[0].replace(",", "")) * (1000 if n[1] else 1) not in stated:
                raise Unreadable(f"it leaves out the ${n[0]}{n[1]} the sentence states")
        rules.append({"id": f"r{len(rules) + 1}", "quote": quote, "outcome": outcome, "when": list(dict.fromkeys(when))})
    if not rules:
        unread = next((f'. "{n["quote"][:60]}" {n["note"].rstrip(".")}' for n in notes
                       if n.get("note", "").startswith("Not read")), "")
        raise Unreadable("no sentence in it says what happens to which request" + unread)
    if len(rules) > 8:
        raise Unreadable("it has more than 8 rules")
    if sum(len(c["options"]) > 1 for c in conditions.values()) > MAX_VAGUE:
        raise Unreadable(f"it has more than {MAX_VAGUE} vague words. Split the ask in two")
    return {"rules": rules, "conditions": conditions, "rest": rest, "notes": notes}


def read(ask: str, visitor: str = "") -> dict:
    """The checked reading, who made it, and why the model was not used."""
    why = "no model is connected"
    if os.environ.get("LLM_GATEWAY_URL"):
        try:
            found, name = by_model(ask, visitor)
            spec = check(ask, found)
            read_quotes = [x["quote"] for x in spec["rules"] + spec["notes"]]
            spec["notes"] += [{"quote": s, "note": "The model found no rule in this sentence."} for s in sentences(ask)
                              if not any(q in s or s in q for q in read_quotes)]
            return spec | {"by": "model", "reader": name, "why": ""}
        except Unreadable as e:
            why = f"the model's reading was not used: {e}"
    return check(ask, by_word_list(ask)) | {"by": "word list", "reader": "word list", "why": why}

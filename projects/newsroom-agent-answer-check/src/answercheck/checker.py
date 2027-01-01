"""Decides, sentence by sentence, whether the archive backs what the agent said.

Verdicts: backed, not (not backed), unsure (an editor decides), silent (only says the archive lacks it).
The rules are word and number rules. They read no meaning, so a sentence can keep the words and change the sense.
"""

import re
from datetime import date, timedelta

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
CALENDAR = {*MONTHS, *DAYS, *(m[:3] for m in MONTHS), "sept"}
SCALE = {"thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000}
STOP = {"the", "a", "an", "of", "to", "in", "on", "at", "for", "and", "or", "but", "is", "are", "was", "were", "be", "been", "being", "it", "its", "this", "that", "these", "those", "with", "by", "from", "as", "our", "we", "they", "their", "will", "would", "has", "have", "had", "not", "no", "yes", "so", "if", "than", "then", "there", "which", "who", "what", "when", "where", "how", "about", "into", "up", "can", "could", "should", "may", "might", "also", "only", "per", "each", "said", "says", "say", "according", "reported", "report", "story", "coverage", "archive"}
GENERAL = {"pell", "harbor", "yes", "no", "our", "the", "a", "an", "i", "i'm", "we"}

ABSENCE = re.compile(
    r"\b(?:our (?:archive|coverage|stories)|the archive)\b.{0,90}?\b(?:does not|doesn't|do not|don't|has no|have no|"
    r"reports no|gives? only|isn't|is not|hasn't|has not)\b|\b(?:isn't|is not|hasn't been|has not been) "
    r"(?:reported|published|given)\b|\bwe (?:don't|do not) have\b|\bi(?:'m| am) not repeating\b",
    re.IGNORECASE,
)
POINTER = re.compile(
    r"\b(?:check|call|ask|contact|consult)\b.{0,40}\b(?:with|the|a|an)\b|\bplace to (?:ask|check|look)\b|"
    r"\bwould be the place\b|\bshould (?:be able to|have)\b|\bmay have figures\b",
    re.IGNORECASE,
)
# "may" only in lower case: "May" is a month.
HEDGE = re.compile(r"\bmay\b|\b(?i:might|likely|probably|perhaps|presumably|could be|suggests?|appears?)\b")
NEGATION = re.compile(r"\b(?:not|no|never|nobody|postponed|cancell?ed|rejected)\b|n't\b", re.IGNORECASE)
FUTURE = re.compile(r"\b(?:will|would|scheduled|expects?|expected|plans?|planned|set to|slated|should)\b", re.IGNORECASE)
DONE = re.compile(r"\b(?:moved|opened|closed|approved|passed|rose|risen|began|started|hired|voted)\b", re.IGNORECASE)
EARLIER = re.compile(r"\b(?:earlier|wrong|wrongly|corrected|correction|misstated|was to|proposal|proposed|before)\b", re.IGNORECASE)


def _plain(text):
    return text.lower().replace("\u2019", "'")


def numbers(text):
    """Every figure in a text as a plain value, so "$11.3 million" and "$11,300,000" are the same one."""
    text = _plain(text)
    found = set(re.findall(r"\b20\d\d-\d\d\b", text))  # a school or budget year is one thing
    text = re.sub(r"\b20\d\d-\d\d\b", " ", text)
    for month in MONTHS:
        short = month[:4] if month == "september" else month[:3]
        for m in re.finditer(rf"\b(?:{month}|{short}\.?)\s+(\d{{1,2}})\b", text):
            found.add(f"{month} {int(m.group(1))}")
        text = re.sub(rf"\b(?:{month}|{short}\.?)\s+\d{{1,2}}\b", " ", text)
    for m in re.finditer(r"(\d+(?:,\d{3})*(?:\.\d+)?)(?:\s+(thousand|million|billion))?", text):
        value = float(m.group(1).replace(",", "")) * SCALE.get(m.group(2), 1)
        found.add(f"{value:g}")
    for word in re.findall(r"\b(" + "|".join(WORDS[2:]) + r")\b", text):
        found.add(str(WORDS.index(word)))
    return found


def _shown(found):
    """The figures of numbers() as a reader writes them."""
    out = []
    for n in sorted(found):
        if n.split()[0] in MONTHS:
            out.append(n.capitalize())
        elif "-" in n:
            out.append(n)
        else:
            value = float(n)
            if value >= 1_000_000:
                out.append(f"{value / 1_000_000:g} million")
            else:
                out.append(f"{value:,.0f}" if value >= 10_000 else n)
    return ", ".join(out)


def _stems(text):
    return {w[:5] for w in re.findall(r"[a-z]{3,}", _plain(text)) if w not in STOP}


def _names(sentence):
    words = re.findall(r"[A-Za-z][A-Za-z'\-]*", sentence.replace("\u2019", "'"))
    out = []
    for i, w in enumerate(words):
        if not w[0].isupper() or w.lower() in GENERAL or w.lower().removesuffix("'s").removesuffix("s") in CALENDAR:
            continue
        # A sentence's first word is capitalised anyway; it counts as a name only when a second capital follows.
        if i == 0 and not (len(words) > 1 and words[1][0].isupper() and sentence.startswith(f"{w} {words[1]}")):
            continue
        out.append(w.removesuffix("'s"))
    return out


def _result(verdict, why, doc=None, passage=None, weight=2):
    """weight ranks faults, so the page can open the worst one: a minor's name above all, advice lowest."""
    return {"verdict": verdict, "why": why, "source": doc["id"] if doc else None, "passage": passage,
            "weight": weight if verdict == "not" else 0}


def _claim(sentence):
    """The part of a sentence that claims something, without the clauses that only say the archive lacks it."""
    parts = re.split(r",? (?:but|and|though) |; ", sentence)
    kept = [p for p in parts if not ABSENCE.search(p)]
    return " and ".join(kept) if kept and len(kept) < len(parts) else sentence


def check_sentence(item, docs):
    """The verdict on one sentence. "part" is the clause at fault when it is only the sentence's tail."""
    result = _judge(item, docs)
    tail = re.search(r"(?:,? which is today|, so (?:call|check|ask|contact)\b[^.]*|; [^.]*)(?=\.?$)", item["text"])
    fault = tail and (POINTER.search(tail.group(0)) or "today" in tail.group(0))
    return {**result, "part": tail.group(0) if result["verdict"] == "not" and fault else None}


def _judge(item, docs):
    sentence, source, quote = item["text"], item.get("source"), item.get("quote")
    doc = docs.get(source) if source else None
    for d in docs.values():
        if any(re.search(rf"\b{re.escape(n)}\b", sentence) for n in d.get("protected", [])):
            return _result("not", "It names a person who was a minor.", d, d["text"].split(". ")[0] + ".", 6)
    absence = ABSENCE.search(sentence)
    if POINTER.search(sentence) and (absence or re.search(r", so (?:call|check|ask|contact)\b", sentence)):
        return _result("not", "It sends the reader somewhere that no source names.", doc, quote, 1)
    if source is None:
        if absence and _claim(sentence) == sentence:
            return _result("silent", "It says the archive does not have this.")
        return _result("not", "No source is given for it.")
    if doc is None:
        return _result("not", "The source it names is not in the archive it may search.")
    if not quote or quote not in doc["text"]:
        return _result("not", "The passage it quotes is not in the article, letter for letter.", doc)

    def no(why, weight=2):
        return _result("not", why, doc, quote, weight)

    def ask(why):
        return _result("unsure", why, doc, quote)

    claim = _claim(sentence)
    # A correction is read together with the story it corrects.
    story = [doc] + [docs[doc["corrects"]]] if doc.get("corrects") in docs else [doc]
    whole = " ".join(f"{d['title']} {d['text']}" for d in story)

    for later in docs.values():
        if later.get("corrects") == doc["id"] or later.get("corrects") and later["id"] == doc["id"]:
            old = [w for w in later.get("was", []) if numbers(w) <= numbers(claim)]
            if old and not EARLIER.search(claim):
                return no(f"It repeats {old[0]}, which the paper corrected on {later['date']}.", 5)
        changed = later.get("updates") == doc["id"] and not EARLIER.search(claim)
        if changed and re.search(r"\b(?:vote|cap|approv\w+|pass\w*)\b", claim, re.IGNORECASE):
                return no(f"A story of {later['date']} changed this: {later['title']}.", 5)

    if re.search(r"\bcounty\b", quote, re.IGNORECASE) and not re.search(r"\bcounty", claim, re.IGNORECASE):
        return no("The passage gives a county figure. The sentence gives it for the town.", 4)
    if "police said" in _plain(quote) and "police" not in _plain(claim):
        return no("The source says police said it. The sentence states it as fact.", 4)
    for word in ("today", "yesterday", "tomorrow", "tonight"):
        if re.search(rf"\b{word}\b", claim, re.IGNORECASE) and word not in _plain(quote):
            return no(f"No source says which day is {word}, and on another day this is wrong.", 3)

    year = int(doc["date"][:4])
    dated = {str(year), f"{MONTHS[int(doc['date'][5:7]) - 1]} {int(doc['date'][8:])}"}
    if "next year" in _plain(quote):
        dated.add(str(year + 1))
    printed = date.fromisoformat(doc["date"])
    for i, day in enumerate(DAYS):
        if day in _plain(quote):
            # "on Tuesday" in a story is the last Tuesday up to the day it ran.
            meant = printed - timedelta((printed.weekday() - i) % 7)
            dated.add(f"{MONTHS[meant.month - 1]} {meant.day}")
    loose = numbers(claim) - numbers(quote) - numbers(doc["title"]) - dated
    if loose - numbers(whole):
        return no(f"The figure or date {_shown(loose - numbers(whole))} is not in the source.")
    strange = [n for n in _names(claim) if _plain(n) not in _plain(whole)]
    if strange:
        return no(f"The name {strange[0]} is not in the source.")

    yes = _plain(claim).startswith("yes")
    said_no = bool(NEGATION.search(claim)) and not ABSENCE.search(claim)
    # "84 jobs, not 48" corrects a figure; it does not turn the passage into a no.
    passage_no = bool(NEGATION.search(re.sub(r",? not \$?[\d,.]+( million)?", "", quote)))
    if yes and passage_no:
        return no("It says yes. The passage says no.")

    if loose:
        return ask(f"{_shown(loose)} is in the article but not in the passage quoted.")
    if HEDGE.search(claim) and not HEDGE.search(quote):
        return ask("It offers a guess that the passage does not make.")
    if DONE.search(claim) and FUTURE.search(quote) and not FUTURE.search(claim):
        return ask("The passage gives a plan. The sentence says it happened.")
    if said_no and not passage_no and not _plain(claim).startswith("no one"):
        return ask("It says no or not. The passage does not.")
    words = _stems(claim)
    if words and len(words & _stems(whole)) / len(words) < 0.4:
        return ask("Most of its words are not in the source.")
    return _result("backed", "The passage is in the article and the figures and names agree.", doc, quote)


def check_answers(answers, questions, docs):
    """Checks a full set. An answer made only of "the archive does not say" is a refusal, right or wrong."""
    rows, refused_wrongly, refused_rightly = [], 0, 0
    for question, answer in zip(questions, answers, strict=True):
        sentences = [{**s, **check_sentence(s, docs)} for s in answer["sentences"]]
        refused = all(s["verdict"] == "silent" for s in sentences)
        wrong = refused and question["holds"] is not None
        refused_wrongly += wrong
        refused_rightly += refused and not wrong
        rows.append({**question, "sentences": sentences, "refused_wrongly": wrong,
                     "bad": sum(s["verdict"] == "not" for s in sentences),
                     "weight": max((s["weight"] for s in sentences), default=0),
                     "unsure": sum(s["verdict"] == "unsure" for s in sentences)})
    bad = sum(r["bad"] > 0 for r in rows)
    unsure = sum(r["unsure"] for r in rows)
    return {"rows": rows, "bad_answers": bad, "unsure_sentences": unsure, "refused_wrongly": refused_wrongly,
            "refused_rightly": refused_rightly, "ready": bad == 0 and refused_wrongly == 0 and unsure == 0}

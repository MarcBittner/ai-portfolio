"""One piece of copy, then one shop's page. Verdicts: fine, corrected, removed, needs_you."""

import re

from . import correct, reach, reading

FINE, CORRECTED, REMOVED, NEEDS_YOU = "fine", "corrected", "removed", "needs_you"
OTHER_FIBER = 'A part under 5 percent is written as "other fiber", as the United States rule says, not by its name.'


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text.strip()) if s]


def analyse(text: str, garment: dict, shop: dict, voice: dict, on_sale: list[str]) -> list[dict]:
    """Every claim in one sentence: where it stands, whether it holds, and what may be done about it."""
    out: list[dict] = []
    taken: list[tuple[int, int]] = []

    def add(m_or_span, topic, ok=True, action="keep", why="", put=""):
        start, end = m_or_span if isinstance(m_or_span, tuple) else m_or_span.span()
        if any(start < e and s < end for s, e in taken):
            return
        taken.append((start, end))
        out.append({"span": (start, end), "topic": topic, "ok": ok, "action": "keep" if ok else action,
                    "why": "" if ok else why, "put": put, "words": text[start:end]})

    def negated(m):
        return bool(reading.NEGATION.search(text[:m.start()]))

    # Label, opacity and size wording holds "no", digits or "dry", so it is read first.
    sheet_label = garment.get("label", "").lower()
    for pattern, needle in ((reading.WOVEN, "sewn-in woven"), (reading.TEARAWAY, "tear-away")):
        for m in pattern.finditer(text):
            add(m, "label", needle in sheet_label, "person", f"The sheet says: {garment.get('label')}.")
    for m in reading.PRINTED.finditer(text):
        add(m, "label", any(w in sheet_label for w in ("printed", "no sewn", "heat")), "person",
            f"The sheet says: {garment.get('label')}.")
    if garment.get("see_through") is False:
        for m in reading.OPAQUE.finditer(text):
            add(m, "opacity")
    for m in reading.SIZES.finditer(text):
        add(m, "sizes", f"{m[1]} to {m[2]}" == garment.get("sizes"), "person", f"The sheet says {garment.get('sizes')}.")

    for m in reading.SHRINK_NEVER.finditer(text):
        add(m, "shrink", False, "fix", f"The sheet says up to {garment['shrink_length_pct']}% shrink in length.",
            correct.shrink_line(garment))
    for m in reading.SHRINK_UP_TO.finditer(text):
        length, width = m[1] or m[3], m[2] or m[4]
        ok = int(length) == garment["shrink_length_pct"] and (not width or int(width) == garment["shrink_width_pct"])
        add(m, "shrink", ok, "fix", f"The sheet says {garment['shrink_length_pct']}% in length, "
            f"{garment['shrink_width_pct']}% in width.", correct.shrink_line(garment))
    for m in reading.PRESHRUNK.finditer(text):
        add(m, "shrink", bool(garment.get("preshrunk")) and not negated(m), "person",
            "Check this against the sheet's preshrunk entry.")

    for m in reading.NO_FACT.finditer(text):
        sport = "sport" if reading.SPORT.search(m[0]) else "test"
        if negated(m):
            add(m, sport, False, "person", "A denial of a property. The sheet has no test either way.")
        else:
            add(m, sport, False, "drop", f'No test on the fact sheet supports "{m[0]}".')

    for m in reading.WEIGHT.finditer(text):
        value = float(m[1])
        sheet = garment["weight_gsm"] if m[2].lower().startswith("g") else garment["weight_oz"]
        add(m, "weight", value == sheet, "fix",
            f"The sheet says {garment['weight_oz']} oz ({garment['weight_gsm']} gsm).", correct.weight_line(garment))
    for pattern, origin in ((reading.USA, "Made in the USA"), (reading.IMPORTED, "Imported")):
        for m in pattern.finditer(text):
            if negated(m):
                add(m, "origin", False, "person", "A denial about origin.")
            else:
                add(m, "origin", garment["origin"] == origin, "fix", f"The sheet says: {garment['origin']}.",
                    correct.origin_line(garment))

    colors = reading.scopes(garment, text)
    previous = 0
    for start, end, claim in reading.fibers(text):
        named = reading.named_colors(text, colors, start, end, previous)
        previous = end
        if re.search(r"\b(?:not|n't|no|without|free of)\s+(?:a\s+)?$", text[:start], re.IGNORECASE):
            add((start, end), "fiber", False, "person", "A sentence that denies a fiber.")
            continue
        reached = reach.reach(garment, shop, on_sale, named)
        wrong = reach.failures(garment, reached, claim)
        why = " ".join(f"{c} is {correct.composition(garment['colors'][c])}." for c in wrong)
        if any(v < reach.SMALL for c in wrong for v in garment["colors"][c].values()):
            why += " " + OTHER_FIBER
        put = correct.fabric_line(garment, reached) if wrong else ""
        # A statement about some of the page's colors has to keep saying which.
        page = reach.sold_here(shop, on_sale)
        if wrong and shop["page"] == "all" and set(reached) != set(page) and ": " not in put:
            put = f"{correct.join(reached)}: {put}"
        add((start, end), "fiber", not wrong, "fix", why, put)
        if not reached and out:
            out[-1]["moot"] = True

    for m in reading.COMPARISON.finditer(text):
        add(m, "opinion", False, "person", f'"{m[0]}" compares with others and nothing on the sheet proves it.')
    for word in voice["unwanted_words"]:
        for m in re.finditer(rf"\b{re.escape(word)}\b", text, re.IGNORECASE):
            add(m, "voice", False, "person", f'The brand does not use the word "{m[0].lower()}".')
    for word in shop["banned_words"]:
        for m in re.finditer(rf"\b{re.escape(word)}\b", text, re.IGNORECASE):
            add(m, "voice", False, "person", f'This shop does not allow the sales word "{m[0].lower()}".')

    rest = list(text)
    for s, e in taken + [(s, e) for s, e, _ in colors]:
        rest[s:e] = " " * (e - s)
    left = reading.LEFT_OVER.search("".join(rest))
    if left:
        out.append({"span": left.span(), "topic": "unread", "ok": False, "action": "person", "put": "",
                    "words": left[0], "why": f'The checker cannot read what "{left[0]}" claims here.'})
    return out


def _result(piece, verdict, after, reasons, claims) -> dict:
    return {"id": piece["id"], "shop": piece["shop"], "field": piece["field"], "before": piece["text"],
            "after": after, "verdict": verdict, "reasons": list(dict.fromkeys(reasons)), "claims": claims}


def check_piece(garment, shop, voice, on_sale, piece, again=True) -> dict:
    text, title = piece["text"], piece["field"] == "title"
    parts = [text] if title else sentences(text)
    claims, reasons, ask, built, dropped_fabric = [], [], [], [], False
    moot = []
    for sentence in parts:
        found = analyse(sentence, garment, shop, voice, on_sale)
        claims += found
        bad = [c for c in found if not c["ok"]]
        reasons += [c["why"] for c in bad]
        ask += [c for c in bad if c["action"] == "person"]
        if not bad:
            if found and all(c.get("moot") for c in found):
                moot.append(len(built))
            built.append(sentence)
        elif title:
            for c in sorted(bad, key=lambda c: -c["span"][0]):
                s, e = c["span"]
                sentence = sentence[:s] + (c["put"].rstrip(".") if c["topic"] == "weight" else "") + sentence[e:]
                dropped_fabric = dropped_fabric or c["topic"] == "fiber"
            built.append(sentence)
        elif not any(c["action"] == "drop" for c in bad):
            # The sentence is rebuilt from the sheet; its other true facts are stated again after the fix.
            new = [c["put"] for c in bad]
            good = {c["topic"] for c in found if c["ok"]} - {c["topic"] for c in bad}
            if "fiber" in good:
                new.append(correct.fabric_line(garment, reach.sold_here(shop, on_sale)))
            new += [line(garment) for topic, line in (("weight", correct.weight_line), ("shrink", correct.shrink_line),
                                                      ("origin", correct.origin_line)) if topic in good]
            built.append(" ".join(dict.fromkeys(new)))

    # A piece that is rebuilt anyway loses the sentences about colors nobody can buy.
    if any(not c["ok"] for c in claims):
        built = [s for i, s in enumerate(built) if i not in moot]
    after = " ".join(built)
    if "!" in after:
        after = after.replace("!", ".")
        reasons.append("The brand voice has no exclamation marks.")
    if title:
        after = correct.tidy(after) if after != text else after
        color = shop["page_color"] if shop["color_in_title"] else None
        if color and color.lower() not in after.lower():
            ask.append({})
            reasons.append(f"This shop wants the color in the title, here {color}.")
        if len(after) > shop["title_limit"]:
            reasons.append(f"The title has {len(after)} characters; this shop allows {shop['title_limit']}.")
            short = correct.shorten(after, shop["title_limit"], color)
            if short:
                after = short
            else:
                ask.append({})
    if ask:
        return _result(piece, NEEDS_YOU, text, reasons, claims)
    if after == text:
        return _result(piece, FINE, text, reasons, claims)
    if not after:
        return _result(piece, REMOVED, "", reasons, claims)
    if again and check_piece(garment, shop, voice, on_sale, {**piece, "text": after}, False)["verdict"] != FINE:
        return _result(piece, NEEDS_YOU, text, [*reasons, "No correction from the sheet passes the check."], claims)
    result = _result(piece, CORRECTED, after, reasons, claims)
    result["dropped_fabric"] = dropped_fabric
    return result


def _append(result: dict, line: str, reason: str) -> None:
    result["after"] = f"{result['after'].rstrip()} {line}"
    result["verdict"] = CORRECTED
    result["reasons"].append(reason)


def check_page(garment, shop, voice, on_sale, pieces, whole_page=True) -> list[dict]:
    results = [check_piece(garment, shop, voice, on_sale, p) for p in pieces]
    if not whole_page:
        return results
    lines = [r for r in results if r["field"] != "title" and r["verdict"] in (FINE, CORRECTED)]
    if not lines:
        return results
    fabric = [r for r in lines if any(c["topic"] == "fiber" for c in r["claims"])]
    home = fabric[-1] if fabric else lines[-1]
    full = correct.fabric_line(garment, reach.sold_here(shop, on_sale))
    if any(r.get("dropped_fabric") for r in results) and not any(full in r["after"] for r in lines) and not fabric:
        _append(home, full, "The fabric came out of the title, so the full fabric line stands here.")
    if not any(c["topic"] == "origin" for r in lines for c in r["claims"]):
        line = correct.origin_line(garment)
        _append(home, line, f'This shop sells by mail, so the page has to say where it is made. No line did. '
                            f'"{line}" comes from the sheet.')
    return results

"""Turns the end state of the graph into what the page shows. No model text except the quoted sentence."""

from datetime import date

from faultpart import systems
from faultpart.checks import CHECKS
from faultpart.graph import RECENT_DAYS
from faultpart.world import MACHINE_TYPES, TODAY

REASONS = {
    "exists": "the part number is not in the parts list",
    "fits": "the part does not fit this serial number",
    "current": "the number has been replaced",
    "quote": "the quoted sentence does not stand in any page",
    "page": "the quoted page is not about this controller and way of failing",
    "bulletin": "an open service bulletin says otherwise",
    "form": "the reply could not be read",
}


def final(state):
    if state.get("stopped"):
        return "stopped", None, None
    last = state["attempts"][-1]
    if last["failed"]:
        return "person", None, last
    return "answer", last["answer"]["part"], last


def source(title, lines, mark=None):
    return {"title": title, "lines": lines, "mark": mark}


def page_source(page, quote):
    mark = next((i for i, s in enumerate(page.sentences) if quote and (s in quote or quote in s)), None)
    return source(page.title, page.sentences, mark)


def recent_fit(state):
    history = state["results"].get("history")
    pages = " ".join(s for p in state.get("pages", []) for s in p.sentences)
    for entry in history["entries"] if history else []:
        age = (TODAY - date.fromisoformat(entry["date"])).days
        if entry["part"] and age <= RECENT_DAYS and entry["part"] in pages:
            return entry
    return None


def headline(state, outcome, part, last):
    fault, results = state["fault"], state["results"]
    if outcome == "stopped":
        return f"Take no part yet. {state['stopped']}"
    if outcome == "person":
        return f"Take no part yet. A person has to look at this: {REASONS[last['failed'][0]]}."
    codes = fault["codes"]
    if part:
        name = results["parts_named"][part]
        text = f"Take {name} {part}."
        cable = "cable set" in name or "harness" in name
        if cable and any(c["fmi"] in (3, 4) for c in codes):
            text += " Leave the sensor here: the code points to the cable, not the sensor."
        elif any(c["fmi"] in (16, 18) for c in codes):
            text += " Leave the sensor here: the code says it is reading true."
        return text
    if not any(c["active"] for c in codes):
        return "Take no part yet. The code is stored but not active now."
    fitted = recent_fit(state)
    if fitted:
        return f"Take no part yet. {fitted['part']} was fitted on {fitted['date']}: find the cause first."
    said = no_part_sentence(state)
    if said:
        step = said[2]
        return f"Take no part yet. {step[:1].upper()}{step[1:]}"
    return "Take no part yet. The model that read the pages named none."


def no_part_sentence(state):
    """A handed page that itself says no part for this code: (page, sentence, what to do instead)."""
    for page in state.get("pages", []):
        for code in state["fault"]["codes"]:
            for sentence in page.body:
                if page.spn != code["spn"] or code["fmi"] not in sentence.failures:
                    continue
                for marker in ("do not order a part. ", "take no part: "):
                    if marker in sentence.text:
                        return page, sentence.text, sentence.text.split(marker, 1)[1]
    return None


def facts(state, part, last):
    fault, results, out = state["fault"], state["results"], []
    book = results.get("codebook")
    if book and all(c["known"] for c in book["codes"]):
        lines = [f"Code {c['spn']}, failure type {c['fmi']}: {c['measured']}, {c['failure']}."
                 for c in book["codes"]]
        who = fault["codes"][0]["controller"]
        out.append({"id": "meaning", "label": "What the code means",
                    "text": f"{lines[0]} Reported by the {who} controller."
                    + (" A second code is active too." if len(lines) > 1 else ""),
                    "sources": [source("Fault code book", lines, 0)]})
    answer = (last or {}).get("answer")
    page = next((p for p in state.get("pages", []) if answer and p.page_id == answer["page"]), None)
    said = None if part else no_part_sentence(state)
    if part:
        entry = next(p for p in results["parts_entry"] if p["number"] == part)
        fits = [f"{f['machine_type']}-{f['serial_from']:04d} to {f['machine_type']}-{f['serial_to']:04d}"
                for f in entry["fits"]]
        sources = [source("Parts list", [f"{part}: {entry['name']}.", f"Fits {', '.join(fits)}."], 1)]
        if page:
            sources.insert(0, page_source(page, answer["quote"]))
        out.append({"id": "why", "label": "Why this part fits this machine",
                    "text": f"The parts list has {part} for {fits[0]}; this is {fault['serial']}.",
                    "sources": sources})
    elif said:
        out.append({"id": "why", "label": "What the page says", "text": said[1],
                    "sources": [page_source(said[0], said[1])]})
    elif page:
        out.append({"id": "why", "label": "What the page says", "text": answer["quote"],
                    "sources": [page_source(page, answer["quote"])]})
    if part:
        out.append(stock_fact(results, part))
    if "history" in results:
        history = results["history"]
        if history is None:
            text, lines = "Unknown: the service history did not answer.", []
        else:
            lines = [f"{e['date']}: {e['text']}" for e in history["entries"]]
            fitted = recent_fit(state)
            text = f"{fitted['date']}: {fitted['text']}" if fitted else lines[0]
        out.append({"id": "history", "label": "Done to this machine before", "text": text,
                    "sources": [source(f"Service history of {fault['serial']}", lines,
                                       next((i for i, x in enumerate(lines) if x == text), None))]
                    if lines else []})
    return out


def stock_fact(results, part):
    shelf, truck = results.get("stock_branch"), results.get("truck")
    lines = []
    if truck is None:
        lines.append("Truck: unknown, its stock list did not answer.")
    elif truck["stock"][0]["pieces"]:
        lines.append(f"Already on the truck: {truck['stock'][0]['pieces']}.")
    if shelf is None:
        lines.append("This branch: unknown, its stock system did not answer.")
    elif shelf["stock"] and shelf["stock"][0]["pieces"]:
        row = shelf["stock"][0]
        lines.append(f"This branch: {row['pieces']} on {row['shelf']}.")
    else:
        lines.append("This branch: 0 pieces.")
        other, orders = results.get("stock_other"), results.get("orders")
        if other is None:
            lines.append("Other branches: unknown, their stock system did not answer.")
        else:
            lines += [f"{r['branch'].capitalize()}: {r['pieces']}." for r in other["stock"]]
        if orders is None:
            lines.append("Supplier orders: unknown.")
        else:
            lines += [f"Ordered at the supplier, due {o['due']}." for o in orders["orders"]]
    return {"id": "stock", "label": "Where the part lies", "text": " ".join(lines),
            "sources": [source("Stock systems", lines)]}


def asked_line(calls):
    asked = list(dict.fromkeys(c["system"] for c in calls))
    silent = list(dict.fromkeys(c["system"] for c in calls if c["status"] != "answered"))
    line = f"{len(asked)} of {len(systems.NAMES)} systems asked, "
    if not silent:
        return line + "all answered.", asked, silent
    unknown = " and ".join(systems.NAMES[s] for s in silent)
    return line + f"{len(silent)} did not answer: what the {unknown} holds is unknown.", asked, silent


def result(state):
    tried = zip(state["attempts"], state["verdicts"], strict=True)
    state = {**state, "attempts": [{**a, "failed": v} for a, v in tried]}
    outcome, part, last = final(state)
    results = dict(state["results"])
    entries = (results.get("parts") or {}).get("parts", [])
    if part and not any(p["number"] == part for p in entries):
        from faultpart.systems import parts_entries

        entries = entries + parts_entries({"numbers": [part]})["parts"]
    results["parts_entry"] = entries
    results["parts_named"] = {p["number"]: p["name"] for p in entries}
    state = {**state, "results": results}
    line, asked, silent = asked_line(state["calls"])
    fault = state["fault"]
    machine = results.get("register") or {}
    kind = MACHINE_TYPES.get(machine.get("machine_type"), "machine")
    return {
        "n": state["n"], "reader": state["reader"], "outcome": outcome, "part": part,
        "machine": f"{kind} {fault['serial']}", "headline": headline(state, outcome, part, last),
        "facts": facts(state, part, last), "line": line, "asked": asked, "silent": silent,
        "calls": [{**c, "name": systems.NAMES[c["system"]]} for c in state["calls"]],
        "attempts": state["attempts"], "prompt": state.get("prompt", ""),
        "handed": [p.page_id for p in state.get("pages", [])],
        "checks": CHECKS,
    }

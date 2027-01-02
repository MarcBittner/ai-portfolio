"""Six checks on what a model answered. None of them knows the right answer."""

from faultpart.world import build

CHECKS = {
    "exists": "the part number stands letter by letter in the parts list",
    "fits": "the part fits this serial number",
    "current": "it is the current number, not a replaced one",
    "quote": "the quoted sentence stands word for word in a page that was handed over",
    "page": "that page is for this controller and this way of failing",
    "bulletin": "no open service bulletin says otherwise",
}


def run(answer, *, serial, codes, pages, parts, replaced, bulletins):
    """Return the ids of the failed checks. A quote may be left out only when no part is named."""
    machine = build().machines[serial]
    part, quote, page_id = answer.get("part"), (answer.get("quote") or "").strip(), answer.get("page")
    failed = []
    if part:
        entry = parts.get(part)
        if not entry:
            failed.append("exists")
        elif not any(t == machine.machine_type and a <= machine.number <= b for t, a, b in entry.fits):
            failed.append("fits")
        if part in replaced:
            failed.append("current")
    if part or quote:
        if not quote or not any(quote in " ".join(p.sentences) for p in pages):
            failed.append("quote")
        page = next((p for p in pages if p.page_id == page_id), None)
        if not page or not any(
            page.controller == c["controller"] and page.spn == c["spn"]
            and any(c["fmi"] in s.failures and (s.text in quote or quote in s.text) for s in page.body)
            for c in codes
        ):
            failed.append("page")
    for b in bulletins:
        about_this = any(b.spn == c["spn"] and c["fmi"] in {f for s in b.body for f in s.failures}
                         for c in codes)
        if b.open and about_this and (part in b.withdraws or (b.replaces and page_id == b.replaces)):
            failed.append("bulletin")
            break
    return failed

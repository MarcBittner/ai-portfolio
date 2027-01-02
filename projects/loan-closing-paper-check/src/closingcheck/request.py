"""The one request to the client. Its id is a fingerprint of the text, so an approval fits one text only."""

import hashlib

from .folder import NAMES, TERM_SHEET
from .rules import day

LEAD = "Dana Whitfield"
CLIENT = "Juniper Flats Storage, LLC"


def source(item):
    """The page an item came from: the project's paper, or the term sheet when the paper is absent."""
    ref = next((r for r in reversed(item.refs) if r.doc != TERM_SHEET), item.refs[-1] if item.refs else None)
    return f"{NAMES.get(ref.doc, ref.doc)}, page {ref.page}" if ref else NAMES.get(item.paper, item.paper)


def text(items, closing, planned, client=CLIENT, lead=LEAD):
    if not items:
        return ""
    things = "this 1 thing" if len(items) == 1 else f"these {len(items)} things"
    lines = [f"To: {client}", f"From: {lead}, deal lead", "Subject: what we need before your loan can close", "",
             f"We now expect to close on {day(closing)}. The term sheet plans {day(planned)}.",
             f"We need {things} from you, starting with what the closing waits on longest.", ""]
    lines += [f"{n}. {i.sentence} (From: {source(i)}.)" for n, i in enumerate(items, 1)]
    return "\n".join([*lines, "", "Thank you."])


def text_id(body):
    return hashlib.sha256(body.encode()).hexdigest()[:16]

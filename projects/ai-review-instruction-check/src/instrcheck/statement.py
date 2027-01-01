"""The statement as a list of blocks. The screen and the Word file are both made from it."""

import io

from docx import Document

from . import wordings
from .draws import AGREED

PLACES = {
    "us": {
        "name": "United States",
        "paragraph": "Heard in a court of the United States. An attorney of record signs each "
        "discovery response or objection in their own name and by signing certifies it to the best "
        "of their knowledge, formed after a reasonable inquiry (Federal Rule of Civil Procedure "
        "26(g)). https://www.law.cornell.edu/rules/frcp/rule_26",
        "signer": "Signature of the attorney of record",
    },
    "ew": {
        "name": "England and Wales, Business and Property Courts",
        "paragraph": "Heard in the Business and Property Courts of England and Wales. Disclosure is "
        "confirmed by a Disclosure Certificate. A legal representative may sign it for the party "
        "only after explaining its significance and with written authority (Practice Direction "
        "57AD, paragraph 12.6). https://www.justice.gov.uk/courts/procedure-rules/civil/rules/"
        "part-57a-business-and-property-courts/practice-direction-57ad-disclosure-in-the-business-"
        "and-property-courts",
        "signer": "Signature of the party, or of its lawyer with written authority",
    },
    "eu": {
        "name": "Mails of people in the EU, going to a court outside it",
        "paragraph": "Mails of people in the EU go to a court outside it. Personal data must be "
        "limited to what is necessary (GDPR Article 5(1)(c)). An order of a court outside the EU is "
        "not by itself enough (Article 48). The transfer needs its own ground, for example Article "
        "49(1)(e) for legal claims. Ground for this transfer, for the lawyer to fill in: "
        "______________. This statement is incomplete until then. "
        "https://www.legislation.gov.uk/eur/2016/679/article/5 https://gdpr-info.eu/art-48-gdpr/ "
        "https://www.edpb.europa.eu/sites/edpb/files/files/file1/edpb_guidelines_2_2018_derogations_en.pdf",
        "signer": "Signature of the responsible lawyer (incomplete until the ground is filled in)",
    },
}


def _p(text, role="text"):
    return {"kind": "para", "role": role, "text": text}


def _h(text):
    return {"kind": "heading", "role": "heading", "text": text}


def build(draws, place, record, total):
    """draws: every draw of this visitor, oldest first. The newest is the one stated."""
    last, spot = draws[-1], PLACES[place]
    wording = wordings.WORDINGS[last["wording"]]
    out = [{"kind": "title", "role": "heading", "text": "Statement on the AI sorting of mails"}]
    if last["stopped"]:
        out.append(_p("Not for signature: stopped", "stop"))
    out += [
        _p("A made-up dispute: City of Port Ellery v. Brenmoor Pumps. All people, mails and "
           "figures are invented. This is no legal advice and no court has looked at it."),
        _h("What was reviewed"),
        _p(f"{total} mails, as given: the mailboxes of five people and two shared boxes, February "
           "to November 2025. The collection itself was not checked."),
        _h("The instruction used"),
        _p(f"Version {wording['version']}, {wording['name']}: {wordings.text(last['wording'])}"),
        _p(f"The AI's marks were recorded on {record['recorded_on']} with {record['model']}."),
        _h("What was agreed beforehand"),
        _p(f"Dated {AGREED['date']}: at least {AGREED['found']} of 100 mails that matter found "
           f"(best estimate), the low end of the range at least {AGREED['found_low']}, at most "
           f"{AGREED['wrong']} of 100 marked mails wrong, and no mail with legal advice in the draw "
           "marked as free to go. These levels are this matter's agreement and no law."),
        _h("Answer for the latest draw"),
        _p(last["answer"], "answer"),
        *[_p(line) for line in last["lines"]],
        _p(last["advice_line"]),
        _p("Mails that matter which the AI rejected in this draw, to be read: "
           + (", ".join(str(no) for no in sorted(last["missed"])) or "none in the draw") + "."),
        *[_p(f"Why it stopped: {r['why']}. Next: {r['next']}") for r in last["reasons"]],
        _h("Every draw"),
        {"kind": "table", "role": "draws",
         "head": ["Draw", "Date", "Seed", "Size", "Wording", "Result"],
         "rows": [[f"Draw {d['no']}", d["date"], str(d["seed"]), str(d["size"]),
                   f"version {d['version']}" + (", before a reset" if d["archived"] else ""),
                   ("stopped: " + "; ".join(r["why"] for r in d["reasons"])) if d["stopped"]
                   else "good enough by what was agreed"] for d in draws]},
        _h("What was not checked"),
        _p("Whether the collection holds all the mails. Attachments (there are none). The mails "
           "outside the draw, which are covered only by the ranges. Whether the reader was right. "
           "The missed mails should be read: their kind counts as well as their number."),
        _h("Who read the sample"),
        _p("A made-up lawyer: the labels written with the invented data. The reader saw neither "
           "the part a mail came from nor the AI's mark."),
        _h("Where the case is heard"),
        _p(f"{spot['paragraph']}", "place"),
    ]
    if last["stopped"]:
        out.append(_p("No signature line: the answer is Stop.", "signer"))
    else:
        out.append(_p(f"{spot['signer']}: ______________________   Date: ________", "signer"))
    return out


def docx(blocks):
    doc = Document()
    for b in blocks:
        if b["kind"] == "title":
            doc.add_heading(b["text"], 0)
        elif b["kind"] == "heading":
            doc.add_heading(b["text"], 2)
        elif b["kind"] == "table":
            table = doc.add_table(rows=1, cols=len(b["head"]), style="Light Grid Accent 1")
            for cell, value in zip(table.rows[0].cells, b["head"], strict=True):
                cell.text = value
            for row in b["rows"]:
                for cell, value in zip(table.add_row().cells, row, strict=True):
                    cell.text = value
        else:
            doc.add_paragraph(b["text"])
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()

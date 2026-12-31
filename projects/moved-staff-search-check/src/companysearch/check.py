"""The same 30 questions, asked as one person, marked against what the file share says today."""

from . import acl, search
from .company import CHANGES, PERSON


def ask_all(company, index, truth, person):
    rows, seen_closed = [], {}
    for item in company.questions:
        question, wanted = item["question"], item["doc"]
        hits = search.find(company, index, person, question)
        for hit in hits:
            if not acl.may_read(truth[hit], person):
                seen_closed[hit] = company.documents[hit]
        top = company.documents[hits[0]] if hits else None
        sentence = search.best_sentence(top, question) if top else ""
        if acl.may_read(truth[wanted], person):
            right = bool(hits) and hits[0] == wanted and item["fact"] in sentence
            outcome = "answered" if right else "missed"
        else:
            right = wanted not in hits
            outcome = "kept hidden" if right else "shown, not allowed"
        rows.append(
            {
                "question": question,
                "about": company.documents[wanted]["team"],
                "right": right,
                "outcome": outcome,
                "file": top["title"] if top else "",
                "sentence": sentence,
                "closed": bool(hits) and not acl.may_read(truth[hits[0]], person),
            }
        )
    return {
        "right": sum(r["right"] for r in rows),
        "total": len(rows),
        "seen_closed": [{"title": d["title"], "team": d["team"]} for d in seen_closed.values()],
        "rows": rows,
    }


def report(company, change, updated):
    if change not in CHANGES:
        raise KeyError(change)
    before_truth, truth = company.truth(None), company.truth(change)
    index = acl.first_index(company)
    lines = acl.import_lines(company, index, truth)
    result = {
        "before": ask_all(company, index, before_truth, PERSON),
        "stale": ask_all(company, index, truth, PERSON),
        "changed_files": len(lines),
        "updated": updated,
    }
    result["current"] = result["stale"]
    result["import_lines"] = []
    if updated:
        result["current"] = ask_all(company, acl.import_documents(index, lines), truth, PERSON)
        result["import_lines"] = lines
    return result

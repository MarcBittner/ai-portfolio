"""The reader list beside each document, in the `acl_info` shape that Google's search imports.

The search's copy changes only through `import_documents`, the same way a real data store
changes only when documents are imported again.
"""

import json

DOMAIN = "example.com"
BUCKET = "YOUR_BUCKET"
EVERYONE = "all-staff"


def address(name):
    return f"{name}@{DOMAIN}"


def acl_info(users, groups):
    principals = [{"group_id": address(g)} for g in groups] + [{"user_id": address(u)} for u in users]
    return {"readers": [{"principals": principals}]}


def may_read(info, person):
    mine = ({"user_id": address(person)}, {"group_id": address(EVERYONE)})
    return any(p in mine for reader in info["readers"] for p in reader["principals"])


def first_index(company):
    return company.truth(None)


def document_line(company, doc_id, info):
    return {
        "id": doc_id,
        "structData": {"title": company.documents[doc_id]["title"]},
        "content": {"mimeType": "text/html", "uri": f"gs://{BUCKET}/files/{doc_id}.html"},
        "acl_info": info,
    }


def import_lines(company, held, wanted):
    """One metadata line for each document whose readers differ."""
    return [
        json.dumps(document_line(company, doc_id, info))
        for doc_id, info in wanted.items()
        if held.get(doc_id) != info
    ]


def import_documents(index, lines):
    """An INCREMENTAL import: a line replaces the document with the same id, the rest stay."""
    updated = dict(index)
    for line in lines:
        document = json.loads(line)
        updated[document["id"]] = document["acl_info"]
    return updated

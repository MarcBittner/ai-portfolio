"""Write the made-up files and their metadata file, ready to copy to a Cloud Storage bucket."""

import json
from html import escape
from pathlib import Path

from . import acl
from .company import load


def export(folder):
    company = load()
    files = Path(folder) / "files"
    files.mkdir(parents=True, exist_ok=True)
    index = acl.first_index(company)
    for doc_id, doc in company.documents.items():
        body = "".join(f"<p>{escape(s)}</p>" for s in doc["sentences"])
        title = escape(doc["title"])
        (files / f"{doc_id}.html").write_text(
            f'<!doctype html><meta charset="utf-8"><title>{title}</title><h1>{title}</h1>{body}\n'
        )
    lines = [json.dumps(acl.document_line(company, i, info)) for i, info in index.items()]
    (Path(folder) / "metadata.jsonl").write_text("\n".join(lines) + "\n")
    return len(lines)

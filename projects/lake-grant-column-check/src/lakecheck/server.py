"""The page and its two read-only addresses. Nothing a visitor sends is stored."""

import json
import os
import re
from functools import cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from lakecheck.__main__ import DATA, load
from lakecheck.preview import preview
from lakecheck.review import grants_added, review
from lakecheck.score import score

WEB = Path(__file__).parent / "web"
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
WORDS = {"reads": "reads it", "name": "sees the name only", "nothing": "nothing", "unknown": "not known"}
DEFAULT = "b-tag"


def terraform(choice):
    """file name -> lines, for today's state and one pull request."""
    files = {}
    for folder in ("today", choice):
        for path in sorted((DATA / "terraform" / folder).glob("*.tf")):
            files[path.name] = path.read_text().rstrip("\n").split("\n")
    return files


def locate(files, address, wanted):
    """The file and line of the resource at `address`: the first line in its block matching `wanted`."""
    kind, _, name = address.partition(".")
    head = f'resource "{kind}" "{name}" {{'
    for filename, lines in files.items():
        if head not in lines:
            continue
        start = lines.index(head)
        end = lines.index("}", start)
        for pattern in (wanted, None):
            for number in range(start, end):
                if pattern is None or re.search(pattern, lines[number]):
                    return filename, number + 1, lines[number].strip()
    return None


def decisive(grant):
    """A pattern for the line of a grant that decides what it reaches."""
    if grant.kind == "tag":
        return re.escape("values = " + json.dumps(list(grant.expression[-1][1])))
    if grant.kind == "table":
        return r"^\s+(name\s+= |wildcard)"
    return r"column_names"


def source_text(path, files, table):
    """Where a path comes from, in words a reviewer can follow."""
    if path.source == "hand":
        how = {"tag": "by tag", "table": "by name", "column-list": "by column name",
               "all-but": "on all columns but some", "iam-allowed": "to IAMAllowedPrincipals"}[path.kind]
        return f"old grant made by hand, in no Terraform file: SELECT on {table} {how}"
    wanted = r"s3:GetObject" if path.kind == "files" else decisive(path.grant) if path.grant else r"."
    found = locate(files, path.source, wanted)
    return f"{found[0]}, line {found[1]}: {found[2]}" if found else ""


def report(answer, owners, files):
    before, after = answer["access"]["before"], answer["access"]["after"]
    out = []
    for reader in answer["access"]["readers"]:
        tables, silent = [], 0
        for database, name in after.lake.tables:
            table = f"{database}.{name}"
            rows, touched = [], False
            for column in after.lake.tables[(database, name)]["columns"]:
                old, new = before.cell(reader["id"], table, column), after.cell(reader["id"], table, column)
                touched = touched or old.status != "nothing" or new.status != "nothing"
                sources = []
                if new.status != "nothing":
                    sources = list(dict.fromkeys(filter(None, (source_text(p, files, table) for p in new.paths))))
                rows.append({"column": column, "personal": owners["columns"].get(table, {}).get(column) == "personal",
                             "before": WORDS[old.status], "after": WORDS[new.status], "reason": new.reason,
                             "sources": sources})
            if touched:
                tables.append({"table": table, "columns": rows})
            else:
                silent += 1
        out.append({"reader": reader["label"], "how": reader.get("how", ""), "tables": tables, "silent": silent})
    return out


def change_view(choice, answer):
    folder = DATA / "terraform" / choice
    lines = (folder / "change.tf").read_text().rstrip("\n").split("\n")
    before, after = answer["access"]["before"], answer["access"]["after"]
    marks = []
    for grant in grants_added(before, after):
        found = locate({"change.tf": lines}, grant.source, decisive(grant))
        if found:
            marks.append(found[1])
    others = sorted(p.name for p in folder.glob("*.tf") if p.name != "change.tf")
    return {"lines": lines, "marks": marks,
            "also": ("The pull request also adds table.tf: the second table, 11 columns. The price: one more nightly job "
                     "to fill it, and the platform sees yesterday's state.")
            if others else ""}


@cache
def answer_for(choice):
    owners = load(DATA / "owners.json")
    answer = review(load(DATA / "plans" / f"{choice}.json"), load(DATA / "grants.json"), owners)
    request = answer["request"]
    after = answer["access"]["after"]
    table = request["table"]
    columns = after.lake.tables[tuple(table.split(".", 1))]["columns"]
    visible = [c for c in columns if after.cell(request["reader"], table, c).status == "reads"]
    personal = {c for c, level in owners["columns"].get(table, {}).items() if level == "personal"}
    sample = load(DATA / "rows.json")
    shared = owners["request"]["needed"]
    files = terraform(choice)
    may_read_files = any(
        p.kind == "files" for (role, _, _), cell in after.cells.items() if role == request["reader"]
        for p in cell.paths)
    labels = {r["id"]: r["label"] for r in answer["access"]["readers"]}
    fine = {r["id"]: r.get("personal_ok", []) for r in answer["access"]["readers"]}
    # Old console grants that show personal columns to someone who should not see them, whatever is chosen.
    old = {labels[role] for (role, t, column), cell in after.cells.items()
           if cell.status == "reads" and owners["columns"].get(t, {}).get(column) == "personal"
           and t not in fine[role] and "*" not in fine[role] and any(p.source == "hand" for p in cell.paths)}
    return {
        "choice": choice, "state": answer["state"], "sentence": answer["sentence"],
        "figures": {"got": request["got"], "needed": request["needed"], "personal": len(request["personal"]),
                    "extra": len(request["extra_tables"]), "extra_tables": request["extra_tables"]},
        "preview": preview(sample, shared, table, visible, personal),
        "checked": "Checked: the platform's own cloud role may read these files in S3 (AWS file storage) directly."
        if may_read_files else
        "Checked: the platform's own cloud role (its sign-in to AWS) may not read these files in S3 (AWS file storage) directly, "
        "so only the grants decide.",
        "unchanged": sorted(old),
        "change": change_view(choice, answer),
        "findings": [{"reader": labels[f["reader"]], "what": f"{f['table']}.{f['column']}", "why": f["reason"]}
                     for f in answer["findings"]],
        "report": report(answer, owners, files),
    }


def start():
    owners = load(DATA / "owners.json")
    request = owners["request"]
    columns = owners["columns"][request["tables"][0]]
    return {"label": request["label"], "needed": len(request["needed"]),
            "forbidden": [c.replace("_", " ") for c, level in columns.items() if level == "personal"],
            "choices": load(DATA / "choices.json"), "default": DEFAULT}


class Handler(BaseHTTPRequestHandler):
    server_version = "lakecheck"
    sys_version = ""
    timeout = 20

    def reply(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/health":
            return self.reply(200, {"status": "ok"})
        if url.path in FILES:
            name, kind = FILES[url.path]
            return self.reply(200, (WEB / name).read_bytes(), kind)
        if url.path == "/api/review":
            choice = parse_qs(url.query).get("choice", [DEFAULT])[0]
            if choice not in load(DATA / "choices.json"):
                return self.reply(422, {"error": "That is not one of the four choices."})
            return self.reply(200, answer_for(choice))
        if url.path == "/api/start":
            return self.reply(200, start())
        if url.path == "/api/score":
            return self.reply(200, score("second"))
        return self.reply(404, {"error": "Nothing here."})

    do_HEAD = do_GET

    def log_message(self, format, *args):
        pass


def serve():
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"listening on {port}", flush=True)
    server.serve_forever()

"""The older claims screen: a small web form with labelled boxes, and the page of a saved case."""
import html
import secrets
import sqlite3
import threading
import urllib.parse

from .pipeline import CARD_STATUS, COLLEAGUE, REASONS, UNKNOWN

LABELS = ["Member number", "Account", "Merchant", "Transaction date", "Amount", "Reason", "Card status",
          "Assigned to", "Question to member", "Answer due"]
KEEP = 600


def form_values(r):
    """The ten boxes of the old screen, taken from the filled form."""
    f = {x["label"]: x["value"] for x in r["fields"]}
    return {"Member number": f["Member"], "Account": f["Account"], "Merchant": f["Shop on statement"],
            "Transaction date": f["Date of charge"], "Amount": f["Amount"],
            "Reason": REASONS.get(r["problem"], ""), "Card status": CARD_STATUS.get(r["card"], UNKNOWN),
            "Assigned to": COLLEAGUE if r["way"] == "person" else "Card team queue",
            "Question to member": r["question"] or "None", "Answer due": r["due"] or ""}


def _page(title, body):
    return (f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{title}</title><style>body{{font:14px monospace;background:#c9d1d9;color:#111;margin:0;"
            f"padding:16px}}main{{max-width:520px;margin:auto;background:#eef1f4;border:2px outset #fff;"
            f"padding:16px}}label,dt{{display:block;font-weight:bold;margin-top:8px}}input{{width:100%;"
            f"max-width:100%;box-sizing:border-box}}dd{{margin:0;overflow-wrap:anywhere}}</style>"
            f"<main><h1>{title}</h1>{body}</main>")


class Screen:
    def __init__(self):
        self.token = secrets.token_hex(16)
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("create table claim (key text, label text, value text, primary key (key, label))")
        self.lock = threading.Lock()
        self.posts = 0
        # Failures for the tests only; nothing on the page sets them.
        self.fail_posts = 0
        self.lose_replies = 0

    def saved(self, key):
        with self.lock:
            rows = dict(self.db.execute("select label, value from claim where key=?", (key,)))
        return rows or None

    def count(self):
        with self.lock:
            return self.db.execute("select count(distinct key) from claim").fetchone()[0]

    def delete_visitor(self, visitor):
        with self.lock:
            self.db.execute("delete from claim where key like ?", (visitor + ".%",))

    def _save(self, key, values):
        with self.lock:
            self.db.executemany("insert or ignore into claim values (?,?,?)", [(key, k, v) for k, v in values.items()])
            self.db.execute("delete from claim where key not in (select key from claim group by key "
                            "order by max(rowid) desc limit ?)", (KEEP,))

    def handle(self, method, path, body, token):
        url = urllib.parse.urlsplit(path)
        key = urllib.parse.parse_qs(url.query).get("key", [""])[0]
        if method == "GET" and url.path == "/claims/new":
            boxes = "".join(f"<label for=f{i}>{n}</label><input id=f{i} name=f{i}>" for i, n in enumerate(LABELS))
            return 200, _page("New claim", f"<form method=post><input type=hidden name=key>{boxes}</form>")
        if method == "GET" and url.path == "/claims/case":
            saved = self.saved(key)
            if not saved:
                return 404, _page("No such claim", "")
            rows = "".join(f"<dt>{n}</dt><dd>{html.escape(saved[n])}</dd>" for n in LABELS)
            return 200, _page("Saved claim", f"<dl>{rows}</dl>")
        if method == "POST" and url.path == "/claims/new":
            if not secrets.compare_digest(token or "", self.token):
                return 403, _page("Refused", "Only the filing robot writes here.")
            self.posts += 1
            if self.fail_posts:
                self.fail_posts -= 1
                return 424, _page("The screen did not answer", "")
            form = {k: v[0] for k, v in urllib.parse.parse_qs(body, keep_blank_values=True).items()}
            self._save(form["key"], {n: form.get(f"f{i}", "") for i, n in enumerate(LABELS)})
            if self.lose_replies:
                self.lose_replies -= 1
                return 424, _page("The answer got lost", "")
            return 200, _page("Saved", "")
        return 404, _page("Not found", "")

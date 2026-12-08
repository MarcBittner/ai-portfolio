"""A bundled mock custodian portal and a small DOM driver that operates it like a browser would:
open a page, fill a form, submit, follow a link, read the text. The same pages are served at /portal."""
from __future__ import annotations

import html
from html.parser import HTMLParser

from .data import STATEMENTS, VAULT


def render(path: str, form: dict | None = None, session: str = "") -> tuple[str, str]:
    """Return (html, session). Pages: /portal/login, /portal/accounts, /portal/statements, /portal/statement/<acct>."""
    form = form or {}
    if path == "/portal/login":
        user, pw = form.get("user", ""), form.get("password", "")
        for handle, (u, p) in VAULT.items():
            if user == u and pw == p:
                hh = handle.split(":")[1].split("-")[0]
                link = '<a id="accounts" href="/portal/accounts">Accounts</a>'
                return _page("Signed in", f"<p>Welcome {html.escape(u)}.</p>{link}"), f"s-{hh}"
        body = ('<form id="login" method="post" action="/portal/login">'
                '<input name="user"><input name="password" type="password"><button id="signin">Sign in</button></form>')
        return _page("Sign in", body + ('<p class="err">Invalid credentials.</p>' if form else "")), ""
    hh = session.removeprefix("s-")
    if not session or hh not in STATEMENTS:
        return _page("Sign in required", '<a id="login-link" href="/portal/login">Sign in</a>'), ""
    st = STATEMENTS[hh]
    if path == "/portal/home":
        return _page("Signed in", '<p>Welcome.</p><a id="accounts" href="/portal/accounts">Accounts</a>'), session
    if path == "/portal/accounts":
        return _page("Accounts", f'<ul><li>{st["acct"]}</li></ul>'
                     '<a id="statements" href="/portal/statements">Statements</a>'), session
    if path == "/portal/statements":
        return _page("Statements", f'<a id="latest" href="/portal/statement/{st["acct"]}">'
                     f'{st["period"]} statement</a>'), session
    if path == f"/portal/statement/{st['acct']}":
        rows = "".join(f"<tr><td>{s}</td><td>{q}</td></tr>" for s, q in st["positions"].items())
        return _page(f"Statement {st['period']}", f'<p id="prose">{html.escape(st["prose"])}</p>'
                     f'<table id="positions"><tr><th>Symbol</th><th>Shares</th></tr>{rows}</table>'), session
    return _page("Not found", "<p>Not found or not your account.</p>"), session


def _page(title: str, body: str) -> str:
    return f"<!doctype html><title>{html.escape(title)}</title><main><h1>{html.escape(title)}</h1>{body}</main>"


class _Dom(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: dict[str, str] = {}
        self.cells: list[list[str]] = []
        self.prose = ""
        self.title = ""
        self._id = ""
        self._tag = ""
        self._row: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self._tag = tag
        if tag == "a" and a.get("id"):
            self.links[a["id"]] = a.get("href", "")
        if tag == "p":
            self._id = a.get("id", "")
        if tag == "tr":
            self._row = []

    def handle_endtag(self, tag):
        if tag == "tr" and self._row is not None:
            self.cells.append(self._row)
            self._row = None
        self._tag = ""

    def handle_data(self, data):
        if self._tag == "title":
            self.title += data
        elif self._tag == "p" and self._id == "prose":
            self.prose += data
        elif self._tag in ("td", "th") and self._row is not None:
            self._row.append(data)


class Browser:
    """Drives render() the way a user would; the password never leaves the vault lookup."""

    def __init__(self) -> None:
        self.session = ""
        self.dom = _Dom()
        self.path = ""

    def goto(self, path: str, form: dict | None = None) -> str:
        page, self.session = render(path, form, self.session)
        self.dom = _Dom()
        self.dom.feed(page)
        self.path = path
        return self.dom.title

    def login(self, vault_handle: str) -> str:
        user, password = VAULT[vault_handle]
        title = self.goto("/portal/login", {"user": user, "password": password})
        self.path = "/portal/home"
        return title

    def click(self, link_id: str) -> str:
        return self.goto(self.dom.links[link_id])

    def statement(self) -> dict:
        positions = {r[0]: int(r[1]) for r in self.dom.cells[1:] if len(r) == 2}
        return {"prose": self.dom.prose, "positions": positions, "title": self.dom.title}

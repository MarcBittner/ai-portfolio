"""Layout-specific parsers that all produce the same record shape."""

from __future__ import annotations

import hashlib
import re
import unicodedata
import xml.etree.ElementTree as ET
from html.parser import HTMLParser


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKC", text)
    return re.sub(r"\s+", "", t)


def content_hash(title: str, body: str) -> str:
    return hashlib.sha256((normalize(title) + "|" + normalize(body)).encode()).hexdigest()[:16]


def _rec(title, body, date, org, number) -> dict:
    return {"title": title.strip(), "body": body.strip(), "published": date.strip(),
            "issuer": org.strip(), "number": number.strip()}


class _Gazette(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items: list[dict] = []
        self._field: str | None = None

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class", "")
        if tag == "div" and cls == "item":
            self.items.append({"title": "", "published": "", "issuer": "", "number": "",
                               "body": ""})
        elif tag in ("h2", "span", "div") and cls in ("title", "pubdate", "org", "no", "content"):
            self._field = {"title": "title", "pubdate": "published", "org": "issuer",
                           "no": "number", "content": "body"}[cls]
        elif tag == "p":
            self._field = "body"

    def handle_endtag(self, tag):
        if tag in ("h2", "span"):
            self._field = None

    def handle_data(self, data):
        if self._field and self.items:
            self.items[-1][self._field] += data


def parse_html(raw: str) -> list[dict]:
    p = _Gazette()
    p.feed(raw)
    return [_rec(i["title"], i["body"], i["published"], i["issuer"], i["number"])
            for i in p.items if i["title"]]


_LABELS = {"标题": "title", "发布机构": "issuer", "日期": "published", "文号": "number"}


def parse_text(raw: str) -> list[dict]:
    out = []
    for block in re.split(r"\n====\n", raw):
        head, _, body = block.strip().partition("\n\n")
        f = {"title": "", "issuer": "", "published": "", "number": ""}
        for line in head.splitlines():
            k, _, v = line.partition("：")
            if k in _LABELS:
                f[_LABELS[k]] = v
        if f["title"]:
            out.append(_rec(f["title"], body, f["published"], f["issuer"], f["number"]))
    return out


def parse_rss(raw: str) -> list[dict]:
    root = ET.fromstring(raw)
    out = []
    for it in root.iter("item"):
        f = {n: it.findtext(n) or "" for n in ("title", "description", "pubDate", "author", "guid")}
        out.append(_rec(f["title"], f["description"], f["pubDate"], f["author"], f["guid"]))
    return out


PARSERS = {"html": parse_html, "text": parse_text, "rss": parse_rss}

import json
from html.parser import HTMLParser

NEEDED = {
    "Organization": ["name", "url"],
    "SoftwareApplication": ["name", "applicationCategory", "offers"],
    "Product": ["name", "offers"],
    "Article": ["headline", "author", "datePublished"],
    "FAQPage": ["mainEntity"],
}


class _Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.blocks: list[list] = []
        self.scripts: list[str] = []
        self.description = ""
        self.stack: list[str] = []
        self.ld = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and (a.get("name") or "").lower() == "description":
            self.description = (a.get("content") or "").strip()
        if tag in ("title", "h1", "h2", "h3", "p", "li"):
            self.blocks.append([tag, ""])
            self.stack.append(tag)
        if tag in ("script", "style"):
            self.ld = tag == "script" and a.get("type") == "application/ld+json"
            self.stack.append(tag)
            if self.ld:
                self.scripts.append("")

    def handle_endtag(self, tag):
        if tag in self.stack:
            del self.stack[len(self.stack) - 1 - self.stack[::-1].index(tag):]

    def handle_data(self, text):
        if self.stack and self.stack[-1] in ("script", "style"):
            if self.ld and self.stack[-1] == "script":
                self.scripts[-1] += text
        elif self.stack and self.blocks:
            self.blocks[-1][1] += text


def _items(value):
    if isinstance(value, list):
        for v in value:
            yield from _items(v)
    elif isinstance(value, dict):
        if "@graph" in value:
            yield from _items(value["@graph"])
        else:
            yield value


def check(html: str) -> list[dict]:
    p = _Page()
    p.feed(html)
    p.close()
    blocks = [(t, " ".join(s.split())) for t, s in p.blocks]
    out = []

    def add(name, ok, good, bad):
        out.append({"check": name, "ok": bool(ok), "note": good if ok else bad})

    title = next((s for t, s in blocks if t == "title"), "")
    add("Title", len(title.split()) >= 3, title, "Say what the page answers in the title, in three words or more.")
    add("Meta description", p.description, "Present.", "Add a one-sentence description.")
    h1 = sum(t == "h1" for t, _ in blocks)
    add("One main heading", h1 == 1, "One H1.", f"Found {h1} H1 headings; keep one.")
    answered = questions = 0
    for i, (t, s) in enumerate(blocks):
        if t in ("h2", "h3") and s.endswith("?"):
            questions += 1
            after = blocks[i + 1] if i + 1 < len(blocks) else ("", "")
            answered += after[0] == "p" and 10 <= len(after[1].split()) <= 60
    add("Questions answered directly", questions and answered == questions,
        f"{answered} question headings, each followed by a short answer.",
        f"{answered} of {questions} question headings have a 10 to 60 word answer right under them."
        if questions else "No heading is a question. Use the buyer's question as a heading.")

    items, broken = [], 0
    for s in p.scripts:
        try:
            items += list(_items(json.loads(s)))
        except (ValueError, RecursionError):
            broken += 1
    add("Structured data reads", p.scripts and not broken, f"{len(p.scripts)} JSON-LD block(s) parse.",
        "A JSON-LD block is not valid JSON." if broken else "No JSON-LD block.")
    problems, types = [], []
    for item in items:
        kind = item.get("@type")
        if not isinstance(kind, str):
            continue
        types.append(kind)
        missing = [f for f in NEEDED.get(kind, []) if not item.get(f)]
        if missing:
            problems.append(f"{kind} lacks {', '.join(missing)}")
    add("Structured data fields", types and not problems, f"{', '.join(types)}: expected fields present.",
        "; ".join(problems) or "No typed item to check.")
    words = sum(len(s.split()) for t, s in blocks if t != "title")
    add("Text without JavaScript", words >= 50, f"{words} words in the HTML itself.",
        f"Only {words} words in the HTML itself; a crawler that runs no script sees little.")
    return out

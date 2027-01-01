"""Read an edition into pages and cut it into passages for the search."""

import hashlib
import re
from pathlib import Path

FOLDER = Path(__file__).parent / "manual"
EDITIONS = {"1": "edition-1.md", "2": "edition-2.md", "2-corrected": "edition-2-corrected.md"}
WINDOW = 90  # words in a passage when cut by length


def read_pages(edition: str) -> list[dict]:
    parts = re.split(r"^=== page (\d+)\n", (FOLDER / EDITIONS[edition]).read_text(), flags=re.MULTILINE)
    return [{"page": int(n), "text": body.strip()} for n, body in zip(parts[1::2], parts[2::2], strict=True)]


def fingerprint(pages: list[dict]) -> str:
    joined = "\n".join(f"{p['page']}\n{p['text']}" for p in sorted(pages, key=lambda p: p["page"]))
    return hashlib.sha256(joined.encode()).hexdigest()[:12]


def _lines(pages):
    """(page, section number, line); a warning box belongs to the heading that follows it."""
    section, waiting, warnings = 0, None, {}
    rows = []
    for p in sorted(pages, key=lambda p: p["page"]):
        for line in p["text"].splitlines():
            if not line.strip():
                continue
            if line.startswith("> "):
                waiting = line[2:]
                rows.append((p["page"], section, waiting))
                continue
            if line.startswith("## "):
                section += 1
                if waiting:
                    warnings[section], waiting = waiting, None
            rows.append((p["page"], section, line.lstrip("# ")))
    return rows, warnings


def section_pages(pages: list[dict]) -> dict[str, int]:
    """Section title (without its number) to the page its heading is on."""
    return {m[1]: p["page"] for p in pages for m in re.finditer(r"^## [\d.]+ (.+)$", p["text"], re.MULTILINE)}


def passages(pages: list[dict], cut: str, keep_warnings: bool) -> list[dict]:
    rows, warnings = _lines(pages)
    words = [(page, sec, w) for page, sec, line in rows for w in line.split()]
    if cut == "length":
        groups = [words[i:i + WINDOW] for i in range(0, len(words), WINDOW)]
    else:
        groups = []
        for item in words:
            if not groups or groups[-1][-1][1] != item[1]:
                groups.append([])
            groups[-1].append(item)
    out = []
    for g in groups:
        text = " ".join(w for *_, w in g)
        if keep_warnings:
            extra = [warnings[s] for s in sorted({sec for _, sec, _ in g}) if s in warnings and warnings[s] not in text]
            text = " ".join([*extra, text])
        seen = sorted({page for page, *_ in g})
        out.append({"page": seen[0], "pages": seen, "text": text})
    return out

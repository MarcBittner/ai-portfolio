"""Reads a Search Console export with one row per query and page."""
import csv
import io
import math
import re
from dataclasses import dataclass

ALIASES = {
    "query": {"query", "queries", "top queries", "keyword"},
    "page": {"page", "pages", "top pages", "url", "landing page", "address"},
    "clicks": {"clicks", "clicks last 28 days"},
    "impressions": {"impressions", "impressions last 28 days"},
    "position": {"position", "average position", "avg position", "avg. position"},
    "clicks_prev": {"clicks_prev", "clicks previous 28 days", "previous clicks"},
    "ai_overview": {"ai_overview", "ai overview", "ai overviews"},
    "chatgpt": {"chatgpt"},
    "perplexity": {"perplexity"},
    "gemini": {"gemini"},
}
REQUIRED = ("query", "page", "clicks", "impressions", "position")
ENGINES = ("ai_overview", "chatgpt", "perplexity", "gemini")
CITED = {"us": "us", "cited": "us", "yes": "us", "others": "others", "other": "others", "not cited": "others",
         "none": "none", "": "none", "no": "none"}
MAX_ROWS = 20_000


class ExportError(ValueError):
    pass


@dataclass
class Row:
    query: str
    page: str
    clicks: float
    impressions: float
    position: float
    clicks_prev: float | None
    engines: dict[str, str]
    brand: bool = False

    @property
    def ai(self) -> str:
        return self.engines["ai_overview"]


def norm_page(url: str) -> str:
    u = re.sub(r"^[a-z]+://", "", url.strip(), flags=re.IGNORECASE)
    u = re.split(r"[?#]", u)[0].rstrip("/")
    host, slash, path = u.partition("/")
    return host.lower().removeprefix("www.") + slash + path


def host_of(page: str) -> str:
    return norm_page(page).partition("/")[0]


def norm_query(q: str) -> str:
    return " ".join(q.lower().split())


def brand_pattern(terms: list[str]) -> re.Pattern | None:
    parts = [r"[\s-]*".join(re.escape(w) for w in t.lower().split()) for t in terms if t.strip()]
    return re.compile(r"\b(?:" + "|".join(parts) + ")") if parts else None


def number(raw: str) -> float:
    v = float(raw.strip().replace(",", "").replace("\u00a0", "").replace(" ", ""))
    if not math.isfinite(v) or not 0 <= v <= 1e12:
        raise ValueError
    return v


def parse(text: str, brand_terms: list[str]) -> tuple[list[Row], list[str]]:
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise ExportError("The export is empty. Paste rows with query, page, clicks, impressions and position.")
    first = text.splitlines()[0]
    delimiter = max("\t;,", key=first.count)
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    header = [" ".join(h.strip().lower().split()) for h in next(reader)]
    col: dict[str, int] = {}
    for name, names in ALIASES.items():
        for i, h in enumerate(header):
            if h in names and name not in col:
                col[name] = i
    missing = [c for c in REQUIRED if c not in col]
    if missing:
        raise ExportError(f"The export has no column for {', '.join(missing)}. It needs one row per query and page, "
                          "with query, page, clicks, impressions and position.")
    notes: list[str] = []
    if "ai_overview" not in col:
        notes.append("No ai_overview column: every search is treated as having no AI answer, so gains read too high.")
    if "clicks_prev" not in col:
        notes.append("No clicks_prev column: technical fixes cannot be counted, because lost clicks are not known.")
    brand = brand_pattern(brand_terms)
    if not brand:
        notes.append("No branded terms set: searches for your own name are counted as growth.")

    merged: dict[tuple[str, str], Row] = {}
    bad: list[str] = []
    try:
        for cells in reader:
            if not any(c.strip() for c in cells):
                continue
            line = reader.line_num
            if len(merged) >= MAX_ROWS:
                raise ExportError(f"The export has more than {MAX_ROWS:,} rows. Keep only the pages on the list.")
            try:
                clicks, impressions = number(cells[col["clicks"]]), number(cells[col["impressions"]])
                position = number(cells[col["position"]])
                prev_raw = cells[col["clicks_prev"]].strip() if "clicks_prev" in col else ""
                prev = number(prev_raw) if prev_raw else None
                query, page = norm_query(cells[col["query"]]), norm_page(cells[col["page"]])
            except (ValueError, IndexError):
                bad.append(f"line {line}: a value is missing, not a number or too large")
                continue
            if not query or not page:
                bad.append(f"line {line}: no query or no page")
                continue
            if clicks > impressions:
                bad.append(f"line {line}: more clicks than impressions")
                continue
            if impressions and position < 1:
                bad.append(f"line {line}: position is below 1")
                continue
            engines = {}
            for e in ENGINES:
                raw = cells[col[e]].strip().lower() if e in col and col[e] < len(cells) else ""
                if raw not in CITED:
                    bad.append(f"line {line}: {e} says “{raw[:20]}”, expected us, others or none (read as none)")
                engines[e] = CITED.get(raw, "none")
            old = merged.get((query, page))
            if old:
                total = old.impressions + impressions
                if total:
                    old.position = (old.position * old.impressions + position * impressions) / total
                old.clicks, old.impressions = old.clicks + clicks, total
                if prev is not None:
                    old.clicks_prev = (old.clicks_prev or 0) + prev
            else:
                merged[query, page] = Row(query, page, clicks, impressions, max(position, 1), prev, engines,
                                          bool(brand and brand.search(query)))
    except csv.Error as e:
        raise ExportError(f"The export could not be read near line {reader.line_num}: {e}") from None
    if bad:
        notes.append(f"{len(bad)} problem(s) in the rows: " + "; ".join(bad[:4]) + ("; …" if len(bad) > 4 else ""))
    if not merged:
        raise ExportError("No usable rows in the export. " + "; ".join(bad[:4]))
    return list(merged.values()), notes

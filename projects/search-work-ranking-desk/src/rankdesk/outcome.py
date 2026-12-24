"""What one request is really worth: branded searches out, AI answers in, then the record of past work."""
from . import claims
from .curve import Curve
from .export import ENGINES, Row, host_of, norm_page, norm_query
from .models import Host, Request, Settings

# Share of a calculated gain that usually arrives, until the site has results of its own.
START_DELIVERY = {"title": 0.5, "merge": 0.6, "refresh": 0.5, "citation": 0.3, "fix": 0.8, "new": 0.3, "groundwork": 1.0}
START_CLICKS = 300
MIN_OVERLAP = 0.4
REDIRECT_LOSS = 0.15
NEW_PAGE_POSITION = 8
RANKS = 20
CLAIMS_HOURS = 2


def delivery(results: list[dict]) -> dict[str, float]:
    out = {}
    for kind, start in START_DELIVERY.items():
        counted = [r for r in results if r["kind"] == kind and r["counts"]]
        promised = sum(r["expected"] for r in counted)
        came = sum(r["monthly"] for r in counted)
        out[kind] = min(1.25, max(0.0, (START_CLICKS * start + came) / (START_CLICKS + promised)))
    return out


def host_settings(page: str, settings: Settings) -> Host:
    host = host_of(page)
    return next((h for h in settings.hosts if host_of(h.host) == host), Host(host=host[:300], label=host[:40]))


def merge_overlap(rows: list[Row], pages: list[str]) -> float:
    """Lowest share, over the pages to retire, of views on searches another page of the group also ranks for."""
    shares = []
    for page in pages[1:]:
        mine = [r for r in rows if r.page == page and not r.brand]
        elsewhere = {r.query for r in rows if r.page != page}
        views = sum(r.impressions for r in mine)
        shares.append(sum(r.impressions for r in mine if r.query in elsewhere) / views if views else 1.0)
    return min(shares, default=1.0)


def gain(req: Request, rows: list[Row], curve: Curve, use_ai: bool) -> float:
    def rate(position: float, ai: str) -> float:
        return curve.rate(position, ai if use_ai else "none")

    if req.kind == "title":
        by_page: dict[tuple[str, bool], float] = {}
        for r in rows:
            key = (r.page, r.brand)
            by_page[key] = by_page.get(key, 0) + r.impressions * rate(r.position, r.ai) - r.clicks
        return sum(max(0.0, g) for g in by_page.values())
    if req.kind == "refresh":
        return sum(r.impressions * (rate(max(1, r.position - req.places), r.ai) - rate(r.position, r.ai)) for r in rows)
    if req.kind == "citation":
        return sum(r.impressions * (curve.rate(r.position, "us") - curve.rate(r.position, "others"))
                   for r in rows if r.ai == "others")
    if req.kind == "fix":
        return sum((r.clicks_prev or 0) - r.clicks for r in rows)
    if req.kind == "new":
        return req.searches * rate(NEW_PAGE_POSITION, "others" if req.ai_answer else "none")
    if req.kind == "merge":
        keep = norm_page(req.pages[0])
        total = 0.0
        by_query: dict[str, list[Row]] = {}
        for r in rows:
            by_query.setdefault(r.query, []).append(r)
        for same in by_query.values():
            now = sum(r.clicks for r in same)
            if len(same) > 1:
                best = max(1, min(r.position for r in same) - req.places)
                total += max(r.impressions for r in same) * rate(best, same[0].ai) - now
            elif same[0].page != keep:
                total -= REDIRECT_LOSS * now
        return total
    return 0.0


NOTHING = {
    "title": "These titles already earn the clicks their position gives. A rewrite can only lose.",
    "merge": "Merging would lose about as many clicks as it wins.",
    "refresh": "These pages are already at the top, or too far down for a refresh to earn clicks.",
    "citation": "The AI answers on these searches already cite this site, or there is no AI answer to win.",
    "fix": "No clicks were lost on these pages, so there is nothing to win back.",
    "new": "Nobody searches for this in the numbers given.",
}


def _steps(req: Request, plain: list[Row], every: list[Row], curve: Curve, share: float,
           measured: bool) -> list[dict]:
    first = {"title": "Gap to a normal click rate", "merge": "One page in place of several",
             "refresh": f"Moving up {req.places:g} places", "citation": "Cited in every AI answer that now leaves us out",
             "fix": "All lost clicks come back", "new": f"New page at position {NEW_PAGE_POSITION}"}[req.kind]
    last = gain(req, plain, curve, True)
    steps = [
        {"label": first, "clicks": gain(req, every, curve, req.kind == "citation"), "note": "all searches"},
        {"label": "Without branded searches", "clicks": gain(req, plain, curve, req.kind == "citation"),
         "note": "people who type our name come anyway"},
        {"label": "With AI answers taking their share", "clicks": last,
         "note": "an AI answer above the results keeps clicks this page cannot win"},
        {"label": "Expected", "clicks": last * share,
         "note": f"{share:.0%} of that, " + ("from the results you counted" if measured
                                             else "a starting guess until you count a result")},
    ]
    return [x for i, x in enumerate(steps) if i != 2 or req.kind not in ("citation", "fix")]


def assess(req: Request, rows: list[Row], settings: Settings, shares: dict[str, float], curve: Curve | None = None,
           measured: frozenset[str] = frozenset()) -> dict:
    pages = list(dict.fromkeys(norm_page(p) for p in req.pages if p.strip()))
    req = req.model_copy(update={"pages": pages})
    host = host_settings(pages[0], settings) if pages else Host(host="")
    sells = any(host_settings(p, settings).sells for p in pages)
    checked = claims.check(req.wording, sells)
    hours = {"dev": req.dev, "content": req.content, "claims": CLAIMS_HOURS if checked["level"] == "review" else 0}
    mine = [r for r in rows if r.page in pages]
    if req.queries and req.kind != "new":
        wanted = {norm_query(q) for q in req.queries}
        mine = [r for r in mine if r.query in wanted]
    plain = [r for r in mine if not r.brand]
    out = {"status": "eligible", "reason": "", "raw": 0.0, "clicks": 0.0, "views": 0.0, "value": 0.0, "hours": hours,
           "steps": [], "claims": checked, "overlap": None, "existing": None, "sells": sells, "site": host.label or host.host,
           "pages": pages, "share": shares[req.kind], "cited": {}, "others_views": 0.0,
           "evidence": [{"query": r.query, "page": r.page, "clicks": r.clicks, "views": r.impressions,
                         "position": round(r.position, 1), "brand": r.brand, "engines": r.engines}
                        for r in sorted(mine, key=lambda r: -r.impressions)[:25]],
           "brand_views": sum(r.impressions for r in mine if r.brand), "all_views": sum(r.impressions for r in mine)}

    def stop(status: str, reason: str) -> dict:
        return {**out, "status": status, "reason": reason}

    if req.kind != "groundwork":
        if not pages:
            return stop("blocked", "Name the page this changes.")
        if req.kind == "merge" and len(pages) < 2:
            return stop("blocked", "A merge needs the page to keep and at least one page to retire.")
        if req.kind == "new":
            wanted = {norm_query(q) for q in req.queries}
            if not wanted:
                return stop("blocked", "Name the searches the new page should answer.")
            ranking = [r for r in rows if r.query in wanted and r.position <= RANKS and r.impressions]
            if ranking:
                best = min(ranking, key=lambda r: r.position)
                out["existing"] = best.page
                return stop("blocked", f"{best.page} already answers “{best.query}” at position {best.position:.1f}. "
                                       "A second page would compete with it. Improve that one.")
        elif not mine:
            return stop("blocked", "No search data for this page in the export, so the outcome cannot be estimated.")
        if req.kind == "fix" and all(r.clicks_prev is None for r in mine):
            return stop("blocked", "The export has no previous clicks for this page, so the loss is not known.")

        # The pages under review are left out, so a weak page does not lower its own yardstick.
        curve = curve or Curve([r for r in rows if r.page not in pages])
        out["steps"] = _steps(req, plain, mine, curve, shares[req.kind], req.kind in measured)
        out["raw"] = gain(req, plain, curve, True)
        out["clicks"] = max(0.0, out["raw"] * shares[req.kind])
        if req.kind == "citation":
            out["views"] = shares["citation"] * sum(r.impressions for r in plain if r.ai == "others")
        out["value"] = out["clicks"] * host.visit_value + out["views"] / 1000 * settings.citation_value
        out["others_views"] = sum(r.impressions for r in plain if r.ai == "others")
        # Per engine: on how many searches its answer cites this site, and how many have an answer.
        out["cited"] = {e: [sum(r.engines[e] == "us" for r in plain), sum(r.engines[e] != "none" for r in plain)] for e in ENGINES}
        if req.kind == "merge":
            out["overlap"] = merge_overlap(mine, pages)
            if out["overlap"] < MIN_OVERLAP:
                return stop("blocked", f"Only {out['overlap']:.0%} of the views are on searches these pages share. "
                                       "They answer different questions, so a merge would lose one of them.")
    if checked["level"] == "stop":
        return stop("blocked", f"Wording cannot go out: “{checked['findings'][0]['phrase']}”. "
                               f"{checked['findings'][0]['why']}")
    if req.kind != "groundwork" and out["raw"] < 1 and out["views"] < 1:
        reason = NOTHING[req.kind]
        if mine and not plain:
            reason = "Only people who type our own name see these pages. They come anyway."
        elif req.kind == "title" and gain(req, plain, curve, False) >= 1:
            reason = "The title is not the problem. The AI answer above it takes the clicks, and a new title cannot win them back."
        return stop("drop", reason)
    return out

"""The bundled scrape target: three synthetic finance pages, each served in four layouts.

All issuers and figures are fictional. The pages are the only thing the agent ever fetches.
"""

from __future__ import annotations

import html

GOALS: dict[str, dict] = {
    "holdings": {
        "title": "Fund holdings table",
        "goal": "Pull every position in the fund: ticker, company, shares, price, daily change.",
        "path": "/funds/aurora-growth/holdings",
        "fields": {"ticker": "ticker", "company": "text", "shares": "int",
                   "price": "money", "change_pct": "pct"},
        "labels": {"ticker": "Ticker", "company": "Issuer", "shares": "Shares",
                   "price": "Last price", "change_pct": "Day change"},
        "rows": [
            ("NRTH", "Northwind Freight Holdings", 18400, 142.35, 1.2),
            ("QRVX", "Quorvex Semiconductor", 9200, 311.80, -0.8),
            ("LMBR", "Lumbar Foods Group", 25000, 48.12, 0.3),
            ("HZLN", "Hazelline Insurance", 7100, 204.67, 2.1),
            ("PRKS", "Parkside Realty Trust", 31500, 27.90, -1.5),
            ("VLTA", "Volta Grid Systems", 12800, 96.45, 0.9),
            ("ORCH", "Orchard Biologics", 5400, 428.10, -2.4),
            ("DNLP", "Dunlop Rail Partners", 16750, 63.28, 0.0),
        ],
    },
    "filings": {
        "title": "Regulatory filings feed",
        "goal": "Collect the latest filings: ticker, form type, filing date, headline.",
        "path": "/filings/latest",
        "protected": True,
        "fields": {"ticker": "ticker", "form": "form", "filed": "date", "headline": "text"},
        "labels": {"ticker": "Ticker", "form": "Form", "filed": "Filed", "headline": "Headline"},
        "rows": [
            ("NRTH", "8-K", "2026-11-30", "Announces CFO transition effective January"),
            ("QRVX", "10-Q", "2026-11-28", "Quarterly report: wafer capacity expanded 14%"),
            ("HZLN", "8-K", "2026-11-27", "Completes acquisition of regional underwriter"),
            ("PRKS", "4", "2026-11-26", "Director purchases 12,000 shares"),
            ("ORCH", "8-K", "2026-11-25", "Phase 2 trial readout scheduled for Q1"),
            ("LMBR", "10-K", "2026-11-24", "Annual report: segment margin up 90 bps"),
            ("VLTA", "8-K", "2026-11-23", "Awarded multi-year grid storage contract"),
            ("DNLP", "10-Q", "2026-11-21", "Quarterly report: freight volumes flat year on year"),
        ],
    },
    "earnings": {
        "title": "Earnings calendar",
        "goal": "List upcoming earnings: ticker, report date, consensus EPS, before or after market.",
        "path": "/calendar/earnings",
        "fields": {"ticker": "ticker", "report_date": "date", "eps_est": "money", "session": "session"},
        "labels": {"ticker": "Ticker", "report_date": "Reports", "eps_est": "EPS est.",
                   "session": "Session"},
        "rows": [
            ("NRTH", "2026-12-09", 1.84, "BMO"),
            ("QRVX", "2026-12-10", 3.27, "AMC"),
            ("LMBR", "2026-12-11", 0.62, "BMO"),
            ("HZLN", "2026-12-14", 2.05, "AMC"),
            ("PRKS", "2026-12-15", 0.41, "BMO"),
            ("VLTA", "2026-12-16", 1.19, "AMC"),
            ("ORCH", "2026-12-17", -0.73, "AMC"),
            ("DNLP", "2026-12-18", 0.88, "BMO"),
        ],
    },
}

VARIANTS: dict[str, str] = {
    "base": "Original layout",
    "renamed": "Redesign: every CSS class renamed",
    "restructured": "Redesign: table replaced by cards",
    "locale": "Locale switch: European number and date formats",
}

CHALLENGE = ("<html><body><h1>Checking your browser</h1>"
             "<p data-challenge=\"1\">Please enable JavaScript and verify you are human.</p></body></html>")


def truth(goal: str) -> list[dict]:
    g = GOALS[goal]
    return [dict(zip(g["fields"], r, strict=True)) for r in g["rows"]]


def _eu_num(v: float, dec: int) -> str:
    s = f"{abs(v):,.{dec}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return ("-" if v < 0 else "") + s


def _cell_text(kind: str, v, locale: bool) -> str:
    if kind == "money":
        return _eu_num(v, 2) + " CHF" if locale else f"${v:,.2f}"
    if kind == "int":
        return _eu_num(v, 0) if locale else f"{v:,}"
    if kind == "pct":
        return (_eu_num(v, 1) + " %") if locale else f"{v:+.1f}%"
    if kind == "date":
        y, m, d = v.split("-")
        return f"{d}.{m}.{y}" if locale else v
    return str(v)


def is_challenge(page: str) -> bool:
    return 'data-challenge="1"' in page


def render(goal: str, variant: str, user_agent: str = "Mozilla/5.0") -> tuple[int, str]:
    g = GOALS[goal]
    if g.get("protected") and "mozilla" not in user_agent.lower():
        return 200, CHALLENGE
    locale = variant == "locale"
    fields = g["fields"]
    rows = [[_cell_text(k, v, locale) for k, v in zip(fields.values(), r, strict=True)]
            for r in g["rows"]]
    esc = [[html.escape(c) for c in r] for r in rows]
    head = f"<h1>{html.escape(g['title'])}</h1>"
    ad = '<aside class="promo">Upgrade to Pro: 15 percent off this week</aside>'
    if variant == "restructured":
        cards = "".join(
            '<article class="tile">' + "".join(
                f'<div class="kv"><span class="k">{html.escape(g["labels"][f])}</span>'
                f'<b class="v" data-label="{html.escape(g["labels"][f])}">{c}</b></div>'
                for f, c in zip(fields, r, strict=True)) + "</article>" for r in esc)
        body = f'<section class="grid-wrap"><div class="grid">{cards}</div></section>'
    else:
        names = {"base": ("tbl", "pos", "c-"), "renamed": ("x9-tbl", "x9-row", "x9-c"),
                 "locale": ("tbl", "pos", "c-")}[variant]
        ths = "".join(f"<th>{html.escape(g['labels'][f])}</th>" for f in fields)
        trs = "".join(
            f'<tr class="{names[1]}">' + "".join(
                f'<td class="{names[2]}{f if variant != "renamed" else i}">{c}</td>'
                for i, (f, c) in enumerate(zip(fields, r, strict=True))) + "</tr>"
            for r in esc)
        body = (f'<table class="{names[0]}"><thead><tr>{ths}</tr></thead>'
                f"<tbody>{trs}</tbody></table>")
    return 200, (f"<!doctype html><html><head><meta charset=utf-8><title>{html.escape(g['title'])}"
                 f'</title><style>body{{font:15px system-ui;margin:1rem}}td,th{{padding:.3rem .6rem;'
                 f'border-bottom:1px solid #ddd;text-align:left}}.tile{{border:1px solid #ccc;'
                 f'padding:.4rem;margin:.3rem}}.grid{{display:grid;grid-template-columns:'
                 f'repeat(2,1fr)}}.k{{color:#666;margin-right:.5rem}}.promo{{background:#fef3c7;'
                 f'padding:.4rem;margin:.5rem 0}}</style></head><body>{head}{ad}{body}</body></html>')

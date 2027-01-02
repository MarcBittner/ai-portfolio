"""The one page, rendered on the server. No script: every control is a form, a link or a fold."""

from html import escape as e

from buyercash import engine, words
from buyercash.words import CASE_COUNT, money

SOURCES = {
    "far2": ("Federal Acquisition Regulation 2.101", "https://www.acquisition.gov/far/2.101"),
    "far13": ("Federal Acquisition Regulation 13.003", "https://www.acquisition.gov/far/13.003"),
    "far135": ("Federal Acquisition Regulation 13.500", "https://www.acquisition.gov/far/13.500"),
    "ota": ("10 U.S.C. 4022", "https://www.law.cornell.edu/uscode/text/10/4022"),
    "sbir": ("15 U.S.C. 638", "https://www.law.cornell.edu/uscode/text/15/638"),
    "cr": ("Congressional Research Service R46595", "https://www.everycrsreport.com/reports/R46595.html"),
    "nist": ("NIST AI Risk Management Framework, Measure", "https://airc.nist.gov/airmf-resources/airmf/5-sec-core/"),
}
WHO = {
    "range": "government sites that test robots",
    "office": "government teams that buy robots",
    "contractor": "firms that build robots for government",
    "maker": "firms that sell robots to businesses",
}
MARK_WORDS = {"budget": "a budget", "signer": "who signs", "by": "by when", "result": "the result to see"}

CSS = """
*{box-sizing:border-box}
body{margin:0;font:16px/1.45 system-ui,sans-serif;color:#1b1f24;background:#fff}
main{max-width:1180px;margin:0 auto;padding:12px 16px 48px}
h1{font-size:1.55rem;line-height:1.2;margin:.3em 0}
h2{font-size:1.15rem;margin:1.6em 0 .4em}
p{margin:.5em 0}
a{color:#0b57a4}
.kinds{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin:10px 0;padding:0;list-style:none}
.kinds li{border:1px solid #d5dae0;border-radius:6px;padding:4px 8px;font-size:.82rem;line-height:1.3}
.kinds b{font-size:1.1rem}
fieldset{border:0;padding:0;margin:8px 0}
legend{font-weight:600;padding:0 0 4px}
.prices{display:flex;flex-wrap:wrap;gap:6px}
.prices label{border:1px solid #8a939d;border-radius:6px;padding:7px 10px;flex:1 1 42%;max-width:11em}
button{font:inherit;font-weight:600;border-radius:6px;padding:10px 18px;border:1px solid #0b57a4;cursor:pointer}
.go{background:#0b57a4;color:#fff}
.plain{background:#fff;color:#0b57a4;font-weight:400;padding:6px 10px}
:focus-visible{outline:3px solid #e8a200;outline-offset:2px}
.row{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
ul.kinds{margin-top:4px}
.small{font-size:.85rem;color:#4c5560}
.big{font-size:1.4rem;line-height:1.3;font-weight:650;margin:.6em 0}
.note{border-left:4px solid #8a939d;padding-left:10px}
.tour{border:2px solid #0b57a4;border-radius:8px;padding:10px 12px;margin:14px 0;background:#f2f7fd}
.box{overflow-x:auto;max-width:100%}
table{border-collapse:collapse;width:100%;font-size:.9rem;font-variant-numeric:tabular-nums}
th,td{border-bottom:1px solid #d5dae0;padding:6px 8px;text-align:right;vertical-align:top}
th:first-child,td:first-child{text-align:left}
.tag{display:inline-block;border:1px solid #1b1f24;border-radius:4px;padding:0 6px;font-size:.78rem;font-weight:700}
.lead td{background:#f2f7fd}
.stop td{border:0;padding:0;text-align:left}
.stop .tour{margin:6px 0}
tr.look{outline:3px solid #0b57a4;outline-offset:-2px}
details{border:1px solid #d5dae0;border-radius:6px;padding:6px 10px;margin:8px 0}
summary{cursor:pointer;font-weight:600}
blockquote{margin:2px 0;padding-left:10px;border-left:3px solid #d5dae0}
.notes{list-style:none;padding:0}
.notes li{margin:10px 0}
@media(min-width:900px){
  .kinds{grid-template-columns:repeat(4,1fr)}
  h1{font-size:2rem}
}
@media(max-width:899px){
  .cards thead{display:none}
  .cards,.cards tbody,.cards tr,.cards td{display:block;width:100%}
  .cards tr{border:1px solid #8a939d;border-radius:8px;margin:10px 0;padding:4px 6px}
  .cards td{display:flex;justify-content:space-between;gap:12px;text-align:right}
  .cards td::before{content:attr(data-label);text-align:left;color:#4c5560}
  .cards td:first-child{display:block;text-align:left}
  .cards td:first-child::before{content:none}
  .cards tr.stop{border:0;padding:0}
}
"""


def _link(key: str, extra: str = "") -> str:
    name, url = SOURCES[key]
    return f'<a href="{url}">{e(name)}{extra}</a>'


def _tour_box(data, plan, step: int, before: engine.Plan | None) -> str:
    yes = sum(r.said_yes for r in plan.rows)
    real = sum(r.real for r in plan.rows)
    tempt = words.tempting_kind(data, plan)
    steps = {
        1: (
            f"Of {len(data.interviews)} people, {yes} said yes. Only {real} offices or firms can really buy. "
            "Open either count to read the quotes and what is missing.",
            "/?price=240000&tour=2#answer",
        ),
        2: (
            f"The button ran {CASE_COUNT} timing cases for each kind of buyer. The large sentence is the answer.",
            "/?price=240000&tour=3#tour",
        ),
        3: (
            f"Look at the outlined row, {words.kind_name(data, tempt).lower()}. "
            f"{words.tempting(data, plan)}",
            "/?price=480000&before=240000&tour=4#answer",
        ),
        4: ("The trial now costs $480,000. The line under the answer says what that changed.", None),
    }
    text, following = steps[step]
    if following:
        nav = f'<a href="{following}">Next</a> <a href="/?price={plan.price}">Close tour</a>'
    else:
        nav = f'<a href="/?price={plan.price}{f"&amp;before={before.price}" if before else ""}">Close tour</a>'
    return f'<div class="tour" id="tour"><b>Stop {step} of 4.</b> {e(text)}<div class="row">{nav}</div></div>'


def _marks(interview: dict, price: int) -> str:
    missing = [MARK_WORDS[m] for m in engine.MARKS if not interview["marks"][m]]
    if missing:
        return "Missing: " + ", ".join(missing) + "."
    short = []
    if interview["budget"] < price:
        short.append(f"budget is {money(interview['budget'])}")
    if interview["signer_limit"] < price:
        short.append(f"signer stops at {money(interview['signer_limit'])}")
    if short:
        return f"All four noted, but below {money(price)}: " + ", ".join(short) + "."
    return "All four noted."


def _interview(data, interview: dict, price: int | None) -> str:
    kind = words.kind_name(data, interview["kind"])
    note = f'<div class="small">{e(interview["note"])}</div>' if interview["note"] else ""
    said = "Said yes." if interview["said_yes"] else "Did not say yes."
    status = _marks(interview, price or data.assumptions["default_price"])
    return (
        f"<li><b>Interview {interview['id']}</b> · {e(kind)}, {e(interview['role'])}. {said}"
        f"<blockquote>{e(interview['quote'])}</blockquote>{note}<div class=\"small\">{e(status)}</div></li>"
    )


def _counts(data, plan) -> str:
    real_ids = {
        i
        for kind in data.assumptions["kinds"]
        for buyer in engine.buyers(data, kind, plan.price)
        for i in buyer.ids
    }
    yes = [i for i in data.interviews if i["said_yes"]]
    real = [i for i in data.interviews if i["id"] in real_ids]
    buyers = sum(r.real for r in plan.rows)

    def fold(title: str, notes: list) -> str:
        items = "".join(_interview(data, i, plan.price) for i in notes)
        return f'<details><summary>{title}</summary><ul class="notes">{items}</ul></details>'

    return (
        f'<h2 id="counts">{len(yes)} said yes. {buyers} could really buy.</h2>'
        '<p class="small">A buyer counts only when the notes hold four things: a budget that exists, who signs, '
        "by when, and the result they need to see. Budget and signer must reach the price. Two people of one office "
        "are one buyer. The marks were set by hand in the data, next to the quote they rest on. No AI is used on this "
        "page.</p>"
        + fold(f"Open the {len(yes)} interviews that said yes", yes)
        + fold(f"Open the {len(real)} interviews behind the {buyers} buyers", real)
    )


def _rows(data, plan, look: str | None, box: str) -> str:
    a = data.assumptions
    lead = words.lead_kind(plan)
    tag = {"sell": "Chosen", "close": "Too close", "none": "Closest"}[plan.verdict]
    marked = set(plan.rivals) or ({lead} if plan.verdict == "sell" or plan.gap else set())
    body = ""
    for row in plan.rows:
        k = a["kinds"][row.kind]
        usual = row.usual
        extra = ""
        if k["quick_purchase_rule"] and plan.price > a["quick_purchase_limit"]:
            half = plan.price // 2
            try:
                engine.check_purchases(plan.price, [half, plan.price - half], a["quick_purchase_limit"])
            except engine.SplitRefused as refused:
                extra = (
                    f'<div class="small">Over the line: {a["longer_way_extra_months"]} more months to sign '
                    f"(an assumption). {e(str(refused))}</div>"
                )
        cells = [
            ("Said they are interested", f"{row.said_yes} of {row.interviews}"),
            ("Could really buy", str(row.real)),
            ("First payment", words.month_name(data, usual.first_payment)),
            ("Money lasts, cases", f"{row.lasts} of {CASE_COUNT}"),
            ("Three-year sales", money(usual.sales)),
            ("Most cash needed", money(usual.cash_needed)),
            ("Carries itself", words.month_name(data, usual.carries, "not in 36 months")),
        ]
        name = f"<b>{e(k['name'])}</b>"
        if row.kind in marked:
            name += f' <span class="tag">{tag}</span>'
        name += (
            f'<div class="small">Before buying: {e(k["needs"])}.<br>Before the first sale: {e(k["setup"])}, '
            f"{money(k['setup_cost'])}.</div>{extra}"
        )
        classes = " ".join(c for c, on in (("lead", row.kind in marked), ("look", row.kind == look)) if on)
        if row.kind == look:
            body += f'<tr class="stop"><td colspan="{len(cells) + 1}">{box}</td></tr>'
        body += f'<tr class="{classes}"><td>{name}</td>' + "".join(
            f'<td data-label="{e(label)}">{e(value)}</td>' for label, value in cells
        ) + "</tr>"
    head = "".join(f"<th>{e(label)}</th>" for label in ("Kind of buyer", *(c[0] for c in cells)))
    return (
        f'<h2 id="rows">The four kinds of buyers, at {money(plan.price)} a trial</h2>'
        f'<p class="note">The rule: at least {a["min_buyers"]} real buyers, money lasting in at least '
        f"{a['min_cases']} of {CASE_COUNT} timing cases, and of those the most three-year sales.</p>"
        f'<p class="small">Signature, trial and yearly license can each be early, usual or late: {CASE_COUNT} cases. '
        "Every other column is the usual case. Each row sells to that kind alone for three years; a second kind is a "
        "later decision. At most two trials run at once.</p>"
        f'<div class="box"><table class="cards"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
    )


def _month_table(data, plan) -> str:
    kind = words.lead_kind(plan)
    usual, late = (engine.run(data, kind, plan.price, case) for case in (engine.USUAL, engine.LATE))
    body = "".join(
        f"<tr><td>{words.month_name(data, u.month)}</td>"
        + "".join(f"<td>{money(v)}</td>" for m in (u, late_month) for v in (m.money_in, m.money_out, m.cash))
        + "</tr>"
        for u, late_month in zip(usual.months, late.months, strict=True)
    )
    return (
        f"<details><summary>Month by month: {e(words.kind_name(data, kind))}</summary>"
        '<div class="box"><table><thead><tr><th>Month</th><th>Usual: in</th><th>out</th><th>cash</th>'
        f"<th>Late: in</th><th>out</th><th>cash</th></tr></thead><tbody>{body}</tbody></table></div></details>"
    )


def assumption_lines(data) -> list[str]:
    a = data.assumptions
    lines = [
        f"Cash {money(a['cash'])} in {words.month_name(data, 1)}. Team {money(a['team_cost_month'])} a month. "
        "Made up.",
        f"A trial runs {a['trials_at_once']} at a time at most, costs {money(a['trial_cost_month'])} a month while "
        f"it runs; a license costs {money(a['license_support_month'])} a month to support. Made up.",
        "Every finished trial is assumed to turn into a yearly license. Real ones will not all do so.",
        f"Over {money(a['quick_purchase_limit'])}, a range trial takes {a['longer_way_extra_months']} more months "
        "to sign. The months are an assumption.",
        "In the late signature case, a new government trial that would be signed from October on waits until "
        f"{words.MONTHS[a['late_budget_waits_until_month'] - 1]}. The month is an assumption.",
        "Government licenses are paid each month after use. This is an assumption.",
        "Large contractors pay 60 days after the invoice. Robot makers pay a trial at signature and a year ahead, "
        "and half of that money is assumed to stay for a second year.",
    ]
    for k in a["kinds"].values():
        sign = " / ".join(words.month_name(data, month) for month in k["sign"])
        trial, license_ = (" / ".join(map(str, k[key])) for key in ("trial", "license"))
        sources = sorted({*k["sign_from"], *k["trial_from"], *k["license_from"], *k["license_from_price"]})
        lines.append(
            f"{k['name']}, early / usual / late: trial signed {sign}; trial {trial} months; license "
            f"{license_} months after the trial. Yearly license {money(k['license_year'])}. "
            f"Before the first sale {money(k['setup_cost'])} (made up). "
            f"From interviews {', '.join(map(str, sources))}."
        )
    return lines


def _assumptions(data) -> str:
    items = "".join(f"<li>{e(line)}</li>" for line in assumption_lines(data))
    rules = (
        f"<li>Up to $350,000 a government buyer may use the simplified, quick way ({_link('far2')}). The rule has a "
        f"wide exception for commercial products, up to $9 million ({_link('far135')}). This made-up tool is fresh "
        "out of research and not yet sold commercially, so the plan does not lean on it.</li>"
        f"<li>One requirement may not be cut into several purchases just to stay under the line "
        f"({_link('far13')}).</li>"
        f"<li>Program offices buy by a prototype agreement. Production can follow without a new competition only if "
        f"the prototype was competed and then finished successfully ({_link('ota')}). The plan assumes both.</li>"
        f"<li>The government year starts on October 1. A stopgap budget usually allows no new projects "
        f"({_link('cr')}).</li>"
        "<li>SBIR Phase III: agencies may give follow-on work without a new competition to the firm that held the "
        f"earlier small business award, when the work derives from, extends or completes it ({_link('sbir')}). This "
        "made-up firm's research came from another kind of contract, so the plan does not count on it. With such an "
        "award the rows for ranges and program offices would have to be worked out again.</li>"
        f"<li>What a buyer wants to see: shown to be valid and reliable, limits written down, fails safely "
        f"({_link('nist', ' 2.5 and 2.6')}).</li>"
    )
    return (
        "<details><summary>Assumptions and sources</summary>"
        f"<ul>{items}</ul><ul>{rules}</ul>"
        '<p class="small">Sources as read on January 1, 2027. The Federal Acquisition Regulation pages carry '
        "the effective date March 13, 2026; agencies may follow newer wording.</p></details>"
    )


def _answer(data, plan, before, tour: int) -> str:
    parts = ['<section id="answer" aria-live="polite">']
    if tour == 2:
        parts.append(_tour_box(data, plan, tour, before))
    parts.append(f'<p class="big">{e(words.headline(data, plan))}</p><p>{e(words.tempting(data, plan))}</p>')
    if tour == 4:
        parts.append(_tour_box(data, plan, tour, before))
    if before:
        parts.append(f'<p class="note">{e(words.compare(data, before, plan))}</p>')
    if tour == 1:
        parts.append(_tour_box(data, plan, tour, before))
    parts.append(_counts(data, plan))
    box = _tour_box(data, plan, tour, before) if tour == 3 else ""
    parts.append(_rows(data, plan, words.tempting_kind(data, plan) if tour == 3 else None, box))
    parts.append(_month_table(data, plan))
    parts.append(f'<p><a href="/plan.csv?price={plan.price}">Take the plan with you</a> (a spreadsheet file)</p>')
    parts.append("</section>")
    return "".join(parts)


def render(data: engine.Data, price: int | None, before: int | None = None, tour: int = 0) -> str:
    a = data.assumptions
    plan = engine.plan(data, price) if price else None
    earlier = engine.plan(data, before) if plan and before and before != price else None
    chosen = price or a["default_price"]
    kinds = "".join(
        f"<li><b>{sum(i['kind'] == key for i in data.interviews)}</b> {e(k['name'].lower())}<br>"
        f'<span class="small">{e(WHO[key])}</span></li>'
        for key, k in a["kinds"].items()
    )
    radios = "".join(
        f'<label><input type="radio" name="price" value="{p}"{" checked" if p == chosen else ""}> {money(p)}</label>'
        for p in a["prices"]
    )
    carried = f'<input type="hidden" name="before" value="{price}">' if price else ""
    answer = _answer(data, plan, earlier, tour) if plan else ""
    interviews = "".join(_interview(data, i, price) for i in data.interviews)
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Which buyers first</title>"
        f"<style>{CSS}</style></head><body><main>"
        "<h1>Which buyers first, so the money lasts until they pay?</h1>"
        "<p>We sell a tool that tests whether a delivery or inspection robot keeps its safety rules. We have "
        f"{money(a['cash'])}, and the team alone costs {money(a['team_cost_month'])} a month. Set the price of a "
        "trial, and see whom to sell to first.</p>"
        f'<p class="small">{len(data.interviews)} people interviewed, by kind of buyer:</p>'
        f'<ul class="kinds" aria-label="Interviews by kind of buyer">{kinds}</ul>'
        f'<form method="get" action="/#answer">{carried}<fieldset><legend>Price of a three-month paid trial</legend>'
        f'<div class="prices">{radios}</div></fieldset><button class="go">Work out the plan</button></form>'
        '<p class="small">Made-up product, people, interviews and figures. Nothing here describes a real agency or '
        "program.</p>"
        '<div class="row"><a href="/?price=240000&amp;tour=1#tour">Take the tour (4 stops)</a>'
        '<form method="get" action="/"><button class="plain">Start over</button></form></div>'
        f"{answer}"
        f'<details><summary>All {len(data.interviews)} interviews</summary><ul class="notes">{interviews}</ul>'
        "</details>"
        f"{_assumptions(data)}"
        "</main></body></html>"
    )

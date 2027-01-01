"""Server-written pages: the one page for the board, and the sum behind each figure."""

from html import escape

from paidoff import maths, view
from paidoff.run import load_rows, price, run


def _page(title: str, body: str) -> str:
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title>'
            f'<link rel="stylesheet" href="/style.css"></head><body class="paper">{body}</body></html>')


def _query(chosen: list[str]) -> str:
    return "?three=" + ",".join(chosen)


def _linked(key: str, template: str, chosen: list[str]) -> str:
    links = {k: f'<a href="/sum/{key}{_query(chosen)}#{k}">{v}</a>' for k, v in view.figures(key).items()}
    return template.format(**links)


def _picture(chosen: list[str]) -> str:
    ideas = run()
    top = max(max(ideas[k].promised, ideas[k].high or 0) for k in chosen)
    bars = []
    for n, k in enumerate(chosen):
        i, y = ideas[k], 8 + n * 44
        wide = lambda x: max(0.0, x) / top * 560  # noqa: E731
        bars.append(f'<text x="0" y="{y + 19}">{n + 1}</text>'
                    f'<rect class="pale" x="24" y="{y}" width="{wide(i.promised):.1f}" height="14"/>'
                    f'<rect class="dark" x="24" y="{y + 16}" width="{wide(i.value or 0):.1f}" height="14"/>')
    return (f'<svg viewBox="0 0 600 140" role="img" aria-label="Promised (pale) and supported (dark) for your '
            f'three">{"".join(bars)}</svg>')


def board(chosen: list[str]) -> str:
    ideas = run()
    gets = []
    for k in chosen:
        i = ideas[k]
        if i.value is None:
            line = "no figure yet: the pilot cannot tell."
        else:
            line = "{value} a year ({low} to {high}). "
            if i.through == "changed":
                line += f"Finance checks {FINANCE}: plans changed, {{changed}} of {{suggested}} now."
            else:
                line += f"Finance checks {FINANCE}: {i.unit}, {{base}} before, {{target}} expected."
        if i.verdict != "Scale":
            line += f" <b>Our advice: {i.verdict.lower()}.</b>"
        gets.append(f"<li><b>{escape(i.name)}</b>: {_linked(k, line, chosen)}</li>")

    value, low, high = view.total(chosen)
    sum_link = f"/sum/total{_query(chosen)}"
    together = (f'Together <a href="{sum_link}#total">{view.dollars(value)}</a> a year '
                f'(<a href="{sum_link}#total_low">{view.dollars(low)}</a> to '
                f'<a href="{sum_link}#total_high">{view.dollars(high)}</a>).')

    rest = [i for i in ideas.values() if i.id not in chosen]
    parts = []
    stops = [f"<li>{escape(i.name)}: {_linked(i.id, view.short_reason(i), chosen)}.</li>"
             for i in rest if i.verdict == "Stop"]
    longer = [escape(i.name) for i in rest if i.verdict == "Measure longer"]
    passed = [escape(i.name) for i in rest if i.verdict == "Scale"]
    if stops:
        parts.append(f"<h2>Stop</h2><ul>{''.join(stops)}</ul>")
    if longer:
        parts.append(f"<h2>Measure until {view.LONGER_UNTIL}</h2><p>{'; '.join(longer)}.</p>")
    if passed:
        parts.append(f"<h2>Proven, but not chosen</h2><p>{'; '.join(passed)}.</p>")
    return _page(
        "The one page for the board",
        f'<main class="board"><p class="noprint"><a href="/{_query(chosen)}">Back</a> '
        f'<button onclick="print()">Print</button></p>'
        f"<h1>Three AI pilots for the whole company</h1>"
        f"<p>Made-up figures. Code wrote this page; no language model.</p>"
        f"<ol>{''.join(gets)}</ol><p><b>{together}</b></p>{_picture(chosen)}{''.join(parts)}</main>",
    )


FINANCE = f"in {view.FINANCE_CHECK}"


def _step(key: str, title: str, working: str, figure: str | None = None) -> str:
    shown = f' <b id="{key}">{figure}</b>' if figure is not None else ""
    anchor = "" if figure is not None else f' id="{key}"'
    return f"<section{anchor}><h2>{escape(title)}</h2><p>{working}{shown}</p></section>"


def sum_page(key: str, chosen: list[str]) -> str:
    i = run()[key]
    f, m = view.figures(key), i.m
    rows = load_rows()[key]
    sign = -1 if i.better == "lower" else 1
    table = []
    for s in range(12):
        before, after = rows[s, :12].mean(), rows[s, 12:].mean()
        table.append(f"<tr><td>site {s + 1}</td><td>{'with' if s < 4 else 'without'}</td><td>{before:.2f}</td>"
                     f"<td>{after:.2f}</td><td>{sign * (after - before):+.2f}</td></tr>")
    steps = [
        _step("promised", "Promised by the sponsor", "A year:", f["promised"]),
        f"<section><h2>One figure per site</h2><p>{escape(i.measure)}. Mean of the 12 weeks before and of the "
        f"12 weeks with the pilot. A positive change is an improvement. "
        f'<a href="/data/{key}/weeks.csv">All weekly rows (CSV)</a></p>'
        f'<div class="scroll"><table><tr><th>Site</th><th>Pilot</th><th>Before</th><th>With pilot</th>'
        f"<th>Change</th></tr>{''.join(table)}</table></div></section>",
        _step("base", "Baseline at the pilot sites before", f"{escape(i.unit)}:", f["base"]),
        _step("with", "Change at the 4 pilot sites (before against after)", "Mean of four:", f["with"]),
        _step("without", "Change at the 8 comparison sites", "Mean of eight:", f["without"]),
        _step("effect", "What the pilot did",
              f"{m.before_after:.2f} − ({m.without:.2f}) = {m.effect:.2f} {escape(i.unit)}. "
              f"Standard error from the spread between sites: {m.se:.2f}, with {m.df:.1f} degrees of freedom, "
              f"so 95% lies within {m.effect:.2f} ± {maths.t975(m.df):.2f} × {m.se:.2f}."),
        _step("apart", "Did the groups move alike before?",
              f"Improvement per week in the 12 weeks before: pilot sites {m.drift_with:+.3f}, others "
              f"{m.drift_without:+.3f}. " + ("No clear difference. This does not prove they would have stayed "
              "alike." if m.can_tell else "They ran apart, so no figure is given.")),
        f'<section><h2>Did it change what people do?</h2><p>Suggestions <b id="suggested">{f["suggested"]}</b>, '
        f'followed <b id="followed">{f["followed"]}</b>, of which the own plan already said the same '
        f'<b id="already">{f["already"]}</b>. Plans changed: <b id="changed">{f["changed"]}</b> '
        f'({i.log.share:.1%}). <a href="/data/{key}/log.csv">Log (CSV)</a></p></section>',
        _money_step("measured", "Money as measured", i, m.effect, f["measured"]),
        f'<section><p>Range as measured: <b id="measured_low">{f["measured_low"]}</b> to '
        f'<b id="measured_high">{f["measured_high"]}</b>.</p></section>',
    ]
    if i.value is not None:
        steps += [
            _step("corrected", "After the correction",
                  f"Whoever picks the best three of twelve also picks luck. All judged effects, as percent of their "
                  f"own baseline, go into one common model; a noisy pilot is pulled further to the middle. Here: "
                  f"{i.percent:.2f}% as measured, {i.corrected:.2f}% after, which is {i.effect:.2f} "
                  f"{escape(i.unit)}. This step uses 4,000 random draws with a fixed seed, so it cannot be redone "
                  f"by hand."),
            _money_step("value", "Supported by the pilot", i, i.effect, f["value"]),
            f'<section><p>Range: <b id="low">{f["low"]}</b> to <b id="high">{f["high"]}</b> '
            f'(95% of 4,000 simulated runs).</p></section>',
            _step("target", "What finance checks", f"{f['base']} before, less the corrected effect: "
                  f"{escape(i.unit)}", f["target"]),
            _step("top", "Simulated runs in the best three", "Out of 100:", f["top"]),
        ]
    if "hours" in f:
        steps.append(_step("hours", "Hours", "Saved a year:", f["hours"]))
    if "needed" in f:
        steps.append(_step("needed", "Changed plans it would need to pass the third best of the others",
                           "About", f["needed"]))
    return _page(f"The sum: {i.name}", f'<main><p><a href="/{_query(chosen)}">Back to the twelve</a> · '
                 f'<a href="/board{_query(chosen)}">Board page</a></p><h1>{escape(i.name)}</h1>'
                 f"<p>All figures are made up.</p>{''.join(steps)}</main>")


def _money_step(key: str, title: str, i, effect: float, figure: str) -> str:
    got = price(i.info, effect, i.log.share)
    share = f" × {i.log.share:.4f} (share of plans changed)" if i.through == "changed" else ""
    if i.hours is None:
        work = f"{effect:.2f} × {i.volume:,} {escape(i.volume_label)} × ${i.worth:,}{share}"
    else:
        hours = float(got.hours)
        counted = min(max(hours, 0), i.named_hours)
        work = (f"{effect:.2f} × {i.volume:,} {escape(i.volume_label)} = {hours:,.0f} hours. Finance named "
                f"{i.named_hours:,} hours{': ' + escape(i.named) if i.named else ''}, so {counted:,.0f} hours × "
                f"${i.worth:,}{share}")
    return _step(key, title, f"{work} = {_exact(got.gross)}, less ${i.cost:,} running cost = "
                 f"{_exact(got.value)} a year. Agreed by: {escape(i.agreed_by)}.", figure)


def _exact(x) -> str:
    return f"{'−' if x < 0 else ''}${abs(float(x)):,.0f}"


def total_page(chosen: list[str]) -> str:
    ideas = run()
    value, low, high = view.total(chosen)
    lines = "".join(
        f"<li>{escape(ideas[k].name)}: " + (
            f'<a href="/sum/{k}{_query(chosen)}#value">{_exact(ideas[k].value)}</a></li>'
            if ideas[k].value is not None else "nothing, its pilot cannot tell</li>")
        for k in chosen
    )
    return _page("The sum: your three", f'<main><p><a href="/board{_query(chosen)}">Back to the board page</a></p>'
                 f"<h1>Your three together</h1><ul>{lines}</ul>"
                 f'<p>Added up: {_exact(value)} a year, shown as <b id="total">{view.dollars(value)}</b>.</p>'
                 f'<p>Range, from adding the three run by run: <b id="total_low">{view.dollars(low)}</b> to '
                 f'<b id="total_high">{view.dollars(high)}</b>.</p></main>')

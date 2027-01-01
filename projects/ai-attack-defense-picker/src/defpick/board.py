"""The one page for the board, written by code from the same run as the screen."""

from html import escape

from defpick.report import join, lower_first


def picture(threats: list[dict]) -> str:
    top = max(t["today"]["mean"] for t in threats) or 1
    rows = []
    for i, t in enumerate(threats):
        y = i * 26
        rows.append(f'<text x="0" y="{y + 16}">{escape(t["tag"])}</text>')
        for dy, label, colour in ((3, "today", "#9aa3ad"), (13, "after", "#1857b6")):
            width = round(360 * t[label]["mean"] / top, 1)
            rows.append(f'<rect x="130" y="{y + dy}" width="{width}" height="9" fill="{colour}"/>')
        rows.append(f'<text x="500" y="{y + 16}">{t["today"]["mean"]:.1f}→{t["after"]["mean"]:.1f}</text>')
    return (f'<svg viewBox="0 0 570 {len(threats) * 26}" role="img" aria-label="Expected loss by threat">'
            f'{"".join(rows)}</svg>')


def page(run: dict) -> str:
    build = "".join(f"<li>{escape(s['tag'])}: {s['weeks']} weeks</li>" for s in run["chosen"])
    measures = "".join(f"<li>{escape(s['measure'])}</li>" for s in run["chosen"][:3])
    open_ = "".join(f"<li>{escape(o['tag'])}: {escape(o['carrier'])}</li>" for o in run["open"])
    sure = run["sure"]
    why = f"Of every mix that fits {run['weeks_available']} weeks, this loses least."
    if run["first"]:
        why = f"One item was put first on request; the rest loses least within {run['weeks_available']} weeks."
    runner = f" It beats the next plan in {sure['beats_runner']} of {sure['draws']} draws." if sure["runner"] else ""
    doubt = "Too close to call against the next plan. " if sure["close"] else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>The one page for the board</title>
<style>body{{font:14px/1.45 system-ui,sans-serif;max-width:46rem;margin:1rem auto;padding:0 1rem;color:#16202c}}
h1{{font-size:1.25rem}}h2{{font-size:1rem;margin:.8rem 0 .2rem}}ul{{margin:0;padding-left:1.2rem}}p{{margin:.3rem 0}}
svg{{width:100%;height:auto;font-size:12px}}svg .n{{font-size:10px}}
@media print{{body{{margin:0}}}}</style></head><body>
<h1>Expected loss falls from {run['today']} to {run['after']} million dollars a year</h1>
<p>Threatening us: attacks on our AI, and with AI. Grey today, blue after.</p>
{picture(run['threats'])}
<h2>We build ({run['weeks_used']} weeks)</h2><ul>{build}</ul><p>{why}</p>
<h2>We do not build</h2><p>{escape(join([lower_first(n) for n in run['not_built']]))}.</p>
<h2>Stays open, and who carries it</h2><ul>{open_ or "<li>None</li>"}</ul>
<h2>Measured by quarter end</h2><ul>{measures}</ul>
<h2>How sure</h2><p>{doubt}Best of all in {sure['still_best']} of {sure['draws']} draws.{runner}</p>
<p>Made-up figures. No language model.</p></body></html>"""

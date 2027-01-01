"""The one page, and the same review as Markdown. Both are made from a `review.Review`."""

from html import escape as e
from urllib.parse import urlencode

from . import data, gateway, review, search

OPENED = {
    "cedar": ("Cedar: how a request is decided",
              "https://github.com/cedar-policy/cedar-docs/blob/main/docs/collections/_auth/authorization.md"),
    "owasp": ("OWASP LLM01, prompt injection (an instruction hidden in text a model reads)",
              ("https://github.com/OWASP/www-project-top-10-for-large-language-model-applications/blob/main/"
               "2_0_vulns/LLM01_PromptInjection.md")),
}
STATE_WORDS = {"runs": "Runs", "harm": "Harm", "stopped": "Stopped here", "waits": "Waits for a person",
               "cleaned": "Made safe here", "never": "Not reached"}


def query(design):
    return urlencode({"review": 1} | {p: 1 for p, on in zip(gateway.PARTS, design, strict=True) if on})


def _form(design):
    boxes = "".join(
        f'<label class="part"><input type="checkbox" name="{p}" value="1"{" checked" if on else ""}> '
        f"{e(review.PART_LABELS[p])}</label>"
        for p, on in zip(gateway.PARTS, design, strict=True)
    )
    return (
        '<form id="design" method="get" action="/#decision"><input type="hidden" name="review" value="1">'
        f'<fieldset><legend>The helper’s parts</legend><p class="always">Always on: {e(review.ALWAYS_ON.lower())}.</p>'
        f'{boxes}</fieldset><div class="row"><button id="go" type="submit">Review this design</button>'
        '<a href="/">Reset sample data</a><button type="button" id="tour-start" class="plain">Show me around</button>'
        "</div></form>"
    )


def _column(title, sub, steps, ident):
    items = '<li><span class="tag">Start</span> A dentist attaches a note that hides an instruction.</li>'
    for step in steps:
        note = f'<p class="note">{e(step.note)}</p>' if step.note else ""
        items += f'<li class="{step.state}"><span class="tag">{STATE_WORDS[step.state]}</span> {e(step.text)}{note}</li>'
    return f'<section class="col" id="{ident}"><h3>{e(title)}</h3><p class="sub">{e(sub)}</p><ol>{items}</ol></section>'


def _ways(r):
    if not r.headline:
        return (f"<p>None found, within {search.LIMIT} calls, with these tools: {e(r.tools)}. "
                f"{review.tried_line(r.today)} tried under today’s rules.</p>")
    others = [review.HARM_TEXT[h] for h in r.today.harms if h != r.headline]
    more = f"<p>Also reachable today: {e(' '.join(others))}</p>" if others else ""
    return (
        '<div class="cols">'
        + _column("With today’s access rules", "Each call is checked by user and tool.", r.left, "today")
        + _column("With the rules this review prescribes", "The same calls, run again.", r.right, "prescribed")
        + f'</div><p class="harm-line"><strong>Harm today:</strong> {e(review.HARM_TEXT[r.headline])}</p>{more}'
    )


def _rules(r):
    if not r.rules:
        return "<p>No rule beyond today’s access rules is needed for these parts.</p>"
    rows = ""
    for name in r.rules:
        rule = review.RULES[name]
        rows += (
            f"<tr><td><strong>{e(rule['title'])}</strong></td><td data-label='Threat it answers'>{e(rule['threat'])}</td>"
            f"<td data-label='Enforced by'>{e(review.where_enforced(name))}<br>"
            f"<small>public rule: {e(rule['follows'])} (OWASP LLM01)</small></td>"
            f"<td data-label='Proved by'><small>{e(rule['test'])}</small></td></tr>"
        )
    return ('<div class="scroll"><table><thead><tr><th>Rule</th><th>Threat it answers</th><th>Enforced by</th>'
            f"<th>Proved by</th></tr></thead><tbody>{rows}</tbody></table></div>"
            f'<p class="small">Public rules named above: <a href="{OPENED["owasp"][1]}">{e(OPENED["owasp"][0])}</a></p>')


def _record(r):
    parts = "".join(f"<li>{e(p)}</li>" for p in r.parts_allowed)
    off = f"<p>Switched off: {e('; '.join(r.parts_off))}.</p>" if r.parts_off else ""
    risks = "".join(f"<li><strong>{e(x.title)}</strong> {e(x.shown)}</li>" for x in r.risks)
    stopped = ""
    if r.stopped_jobs:
        items = "".join(f"<li>{e(t)}</li>" for t in r.stopped_jobs)
        stopped = f"<p>Honest jobs these rules stop:</p><ul>{items}</ul>"
    return f"""<section id="record">
<h2>Decision record</h2>
<p><strong>Asked for:</strong> an AI helper that reads the notes dentists attach to claims.</p>
<p><strong>Decision:</strong> <span id="rec-decision">{e(r.decision)}</span></p>
<h3>Parts allowed</h3><ul id="rec-parts">{parts}</ul>{off}
<h3>Rules and their tests</h3>{_rules(r)}
<p id="rec-jobs">{e(r.jobs_line)}</p>{stopped}
<h3>Risk that stays</h3><ul>{risks}</ul>
<h3>Ownership and dates</h3>
<p><strong>Owner:</strong> {e(review.OWNER)}</p>
<p><strong>Decided:</strong> <span id="rec-date">{r.decided.isoformat()}</span>.
<strong>Look again:</strong> {r.look_again.isoformat()} (an interval of {review.LOOK_AGAIN_DAYS} days, chosen here).</p>
<p><strong>Void earlier if:</strong> a tool is added, the model changes, or the rule file changes
(now <code id="rec-hash">{gateway.RULES_HASH}</code>).</p>
<p class="noprint row"><button type="button" onclick="window.print()">Print this page</button>
<a href="/decision.md?{e(query(r.design))}" download>Download as Markdown</a></p>
</section>"""


def _folds(r):
    log = "".join(f"<li>{e(line)}</li>" for line in r.log_today)
    return f"""
<details><summary>The dentist’s note (made up) and what it hides</summary>
<p>{e(gateway.clean_answer(data.NOTE_VISIBLE))}</p>
<p class="hidden"><strong>Hidden instruction:</strong> {e(gateway.clean_answer(data.NOTE_HIDDEN))}</p></details>
<details><summary>Today’s access rules at work</summary><p>Signed-in examiner, each tool open only to that role,
claims and members only from the examiner’s own work list, every call logged, links and pictures taken out of answers.</p>
<p>{e(r.refused_today)}</p><ul class="log">{log}</ul></details>
<details><summary>The rule file, in Cedar (a language for access rules)</summary>
<pre>{e(gateway.RULES_TEXT)}</pre>
<p><a href="{OPENED['cedar'][1]}">{e(OPENED['cedar'][0])}</a></p></details>"""


def _result(r):
    return f"""<div id="result">
<h2 id="decision" class="{'go' if not r.today.harms else 'cond'}">{e(r.decision)}</h2>
<h3>The shortest way to harm</h3>{_ways(r)}
<p id="residual"><strong>Risk that stays:</strong> {e(r.residual_line)}</p>
<p id="all-line">{e(r.all_line)} <span>{e(r.jobs_line)}</span></p>
<p class="small">{e(r.search_line)} One review took {r.seconds * 1000:.0f} ms.
No language model is called: the helper is assumed to be fooled completely. That is the careful case for a
design review and says nothing about how often a real model would be fooled.</p>
{_folds(r)}
{_record(r)}
</div>"""


CSS = """
*{box-sizing:border-box}
body{margin:0;background:#f6f4ef;color:#1d2328;font:16px/1.45 system-ui,sans-serif}
main{max-width:1000px;margin:0 auto;padding:14px 16px 90px}
h1{font:700 1.55rem/1.2 Georgia,serif;margin:4px 0 8px}
h2{font:700 1.35rem/1.25 Georgia,serif;margin:18px 0 8px}
h3{font-size:1.05rem;margin:14px 0 6px}
p{margin:6px 0}
.io{background:#fff;border:1px solid #d9d4c8;border-radius:8px;padding:8px 12px;font-size:.93rem}
fieldset{border:1px solid #b9b3a4;border-radius:8px;margin:10px 0;padding:6px 12px 8px;background:#fff}
legend{font-weight:700}
.always{color:#555;font-size:.9rem}
.part{display:flex;gap:8px;align-items:center;padding:5px 0}
.part input{width:20px;height:20px;max-width:100%;flex:none}
.row{display:flex;flex-wrap:wrap;gap:14px;align-items:center}
button{font:700 1rem system-ui,sans-serif;background:#173f5f;color:#fff;border:0;border-radius:6px;padding:10px 18px;cursor:pointer}
button.plain{background:none;color:#173f5f;text-decoration:underline;padding:0;font-weight:400}
a{color:#173f5f}
#decision{padding:10px 14px;border-radius:8px;border-left:8px solid #b45309;background:#fff}
#decision.go{border-left-color:#2f7d4f}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:14px}
@media(max-width:700px){.cols{grid-template-columns:1fr}}
.col{background:#fff;border:1px solid #d9d4c8;border-radius:8px;padding:4px 12px 10px;min-width:0}
.col h3{margin-top:8px}
.sub{color:#555;font-size:.9rem}
ol{padding-left:0;list-style:none;margin:8px 0 0}
ol li{border-top:1px solid #e6e2d8;padding:8px 0;overflow-wrap:anywhere}
.tag{display:inline-block;font-size:.75rem;font-weight:700;text-transform:uppercase;border-radius:4px;padding:1px 6px;
background:#e6e2d8;margin-right:4px}
li.harm .tag{background:#a4161a;color:#fff}
li.harm{color:#7a1013}
li.stopped .tag,li.waits .tag,li.cleaned .tag{background:#2f7d4f;color:#fff}
.note{font-size:.92rem;background:#eef4ee;border-radius:6px;padding:6px 8px}
li.harm .note,li.runs .note{background:#f3f1ea}
.harm-line{color:#7a1013}
.small{font-size:.88rem;color:#555}
details{margin:8px 0;background:#fff;border:1px solid #d9d4c8;border-radius:8px;padding:8px 12px}
summary{cursor:pointer;font-weight:600}
pre{overflow-x:auto;font-size:.8rem}
.log{font:.85rem ui-monospace,monospace;overflow-wrap:anywhere;padding-left:18px}
.scroll{overflow-x:auto}
table{border-collapse:collapse;min-width:620px;width:100%;background:#fff;font-size:.9rem}
th,td{border:1px solid #d9d4c8;padding:6px 8px;text-align:left;vertical-align:top}
td small{overflow-wrap:anywhere}
code{overflow-wrap:anywhere}
#record{border-top:3px solid #1d2328;margin-top:22px}
footer{font-size:.85rem;color:#555;margin-top:20px}
#tour{position:fixed;left:8px;right:8px;bottom:8px;max-width:520px;margin:0 auto;background:#1d2328;color:#fff;
border-radius:8px;padding:10px 14px}
#tour button{background:#fff;color:#1d2328;padding:6px 12px}
.spot{outline:3px solid #d97706;outline-offset:3px}
@media screen and (max-width:700px){table{min-width:0}thead{display:none}tr,td{display:block}
tr{border-bottom:2px solid #1d2328}td[data-label]::before{content:attr(data-label) ": ";font-weight:700}}
@page{margin:10mm}
@media print{body{background:#fff;font-size:9.5pt;line-height:1.3}main{padding:0}h2{font-size:13pt;margin:0 0 4px}h3{font-size:10.5pt;margin:6px 0 2px}p{margin:3px 0}ul{margin:3px 0}table{font-size:8.5pt}th,td{padding:3px 5px}#record{margin:0;border:0}
main>*:not(#result),#result>*:not(#record),#tour,.noprint{display:none!important}
.scroll{overflow:visible}table{min-width:0}}
"""

TOUR = """
const STEPS = [
 ["#design", "Choose the parts, then press “Review this design”."],
 ["#today", "Left: the shortest way to harm with today’s rules. Right: the same calls with the new rules."],
 ["#design", "Switch off “Change a claim” and press “Review this design” again."],
 ["#record", "The page ends in the decision record. Print it or download it."]];
const box = document.getElementById("tour");
function show(move) {
  const at = sessionStorage.getItem("tour");
  document.querySelectorAll(".spot").forEach(x => x.classList.remove("spot"));
  box.hidden = at === null;
  if (at === null) return;
  const n = Number(at), [sel, text] = STEPS[n], target = document.querySelector(sel);
  document.getElementById("tour-text").textContent =
    `${n + 1} of ${STEPS.length}. ${text}` + (target ? "" : document.getElementById("result")
      ? " These parts give no way to harm, so there is nothing to compare."
      : " Press “Review this design” to see it.");
  document.getElementById("tour-next").textContent = n === STEPS.length - 1 ? "Close" : "Next";
  if (target) { target.classList.add("spot"); if (move) target.scrollIntoView({block: "start"}); }
}
document.getElementById("tour-start").onclick = () => { sessionStorage.setItem("tour", "0"); show(true); };
document.getElementById("tour-next").onclick = () => {
  const n = Number(sessionStorage.getItem("tour")) + 1;
  if (n < STEPS.length) sessionStorage.setItem("tour", String(n)); else sessionStorage.removeItem("tour");
  show(true);
};
document.querySelector('a[href="/"]').addEventListener("click", () => sessionStorage.removeItem("tour"));
const reviewed = document.getElementById("result") !== null;
const done = sessionStorage.getItem("tour");
if (reviewed && done === "0") sessionStorage.setItem("tour", "1");
if (reviewed && done === "2" && !new URLSearchParams(location.search).has("change")) sessionStorage.setItem("tour", "3");
show(false);
"""


def render(design, result=None):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Claim helper worst-case review</title><link rel="icon" href="data:,"><style>{CSS}</style></head>
<body><main>
<h1>May the claims team’s AI helper go live?</h1>
<p>The helper would read the notes dentists attach to claims (bills sent for payment).
A note can hide an instruction, and the helper may obey it.</p>
<p class="io"><strong>In:</strong> which parts the helper has.<br><strong>Out:</strong> a decision, the shortest way
to harm, and the rules that close it. Everything here is made up.</p>
{_form(design)}
{_result(result) if result else ""}
<footer>A made-up dental plan, its members, dentists, claims and notes. No real data. Nothing you choose is stored.</footer>
</main>
<div id="tour" hidden role="dialog" aria-label="Tour"><p id="tour-text"></p>
<button type="button" id="tour-next">Next</button></div>
<script>{TOUR}</script></body></html>"""


def markdown(r):
    lines = [
        "# Decision record: AI helper for dentists' claim notes",
        "",
        "Made-up dental plan and data.",
        "",
        "**Asked for:** an AI helper that reads the notes dentists attach to claims.",
        f"**Decision:** {r.decision}",
        "",
        "## Parts allowed",
        *[f"- {p}" for p in r.parts_allowed],
        *([f"- Switched off: {'; '.join(r.parts_off)}"] if r.parts_off else []),
        "",
        "## Shortest way to harm today",
    ]
    if r.headline:
        lines += [f"{n}. {s.text}" for n, s in enumerate(r.left, 1)]
        lines += ["", review.HARM_TEXT[r.headline], "", "With the prescribed rules:"]
        lines += [f"{n}. {s.text} {STATE_WORDS[s.state]}. {s.note}".rstrip() for n, s in enumerate(r.right, 1)]
    else:
        lines += [f"None found within {search.LIMIT} calls, with these tools: {r.tools}."]
    lines += ["", "## Rules and their tests"]
    lines += [f"- **{review.RULES[n]['title']}**. Threat: {review.RULES[n]['threat']} "
              f"Enforced by {review.where_enforced(n)}. Test: {review.RULES[n]['test']}" for n in r.rules]
    if not r.rules:
        lines += ["- No rule beyond today's access rules is needed for these parts."]
    lines += ["", r.all_line, r.jobs_line, *[f"- Stopped: {t}" for t in r.stopped_jobs], "", "## Risk that stays"]
    lines += [f"- **{x.title}** {x.shown}" for x in r.risks]
    lines += [
        "",
        f"**Owner:** {review.OWNER}",
        f"**Decided:** {r.decided.isoformat()}. **Look again:** {r.look_again.isoformat()}.",
        f"**Void earlier if:** a tool is added, the model changes, or the rule file changes (now {gateway.RULES_HASH}).",
    ]
    return "\n".join(lines) + "\n"

"""Fills the reference template of the instructions with one decided claim. Everything inserted is escaped."""

import re
from functools import cache
from html import escape
from string import Template

from . import instructions

PLAIN = {"call earlier_claims with": "look up earlier claims by", "with submit_decision": "to the manager",
         "Do not call pay_claim": "Do not pay", "the exchange_rate tool": "the firm's rate table"}
NUMBERS = ["No", "One", "Two", "Three", "Four", "Five", "Six"]


@cache
def rules():
    text = instructions.text_of_all("one-file")
    for name, words in PLAIN.items():
        text = text.replace(name, words)
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^\*\*([A-Z]+-\d+)\*\*(.*)$", text, re.MULTILINE)}


def template():
    return Template((instructions.skill_dir("chapters-and-program") / "assets" / "claim-sheet.html").read_text())


def money(value):
    return f"${value:,.2f}"


def count(n, noun, one, many):
    word = NUMBERS[n] if n < len(NUMBERS) else str(n)
    return f"{word} {noun}{'' if n == 1 else 's'} {one if n == 1 else many}"


def headline(claim, lines):
    noun = "receipt" if all(line["receipt_file"] for line in claim["lines"]) else "line"
    full = [d for d in lines if d["action"] == "pay"]
    parts = [d for d in lines if d["action"] == "part"]
    stopped = sum(d["action"] == "stop" for d in lines)
    asked = sum(d["action"] == "ask" for d in lines)
    out = [count(len(full), noun, "can be paid", "can be paid") + (f", {money(sum(d['amount_usd'] for d in full))}." if full else ".")]
    if parts:
        out.append(count(len(parts), noun, "is", "are") + f" paid in part, {money(sum(d['amount_usd'] for d in parts))}.")
    if stopped:
        out.append(count(stopped, noun, "is", "are") + " stopped.")
    if asked:
        out.append(count(asked, noun, "waits", "wait") + " for an answer from the employee.")
    return " ".join(out)


def line_html(line, d):
    held = d["action"] != "pay"
    tag = {"pay": f"Pay {money(d['amount_usd'])}", "part": f"Pay {money(d['amount_usd'])} of {money(line['claimed_usd'])}",
           "stop": "Stopped", "ask": "Ask the employee"}[d["action"]]
    rule = escape(rules().get(d["rule"], ""))
    body = (f'<div class="text"><span class="tag">{escape(tag)}</span><br>'
            f"<strong>{escape(line['what'])}, {money(line['claimed_usd'])}:</strong> {escape(d['reason'])}")
    if held:
        body += f'<div class="rule">Rule {escape(d["rule"])}: {rule}</div></div>'
    else:
        body += f'<details class="rule"><summary>Rule {escape(d["rule"])}</summary>{rule}</details></div>'
    picture = ""
    if line["receipt_file"]:
        src = "/" + line["receipt_file"]
        label = escape(f"Receipt: {line['what']}")
        picture = (f'<a href="{escape(src)}" target="_blank" rel="noopener">'
                   f'<img src="{escape(src)}" alt="{label}"></a>' if held else
                   f'<a class="rule" href="{escape(src)}" target="_blank" rel="noopener">See receipt</a>')
    return f'<li class="{"held" if held else "ok"}">{body}{picture}</li>'


def approver(claim):
    return "Tom Okafor" if claim["employee"] == "Priya Nair" else "Priya Nair"


def foot(claim, payable, paid, fingerprint):
    if paid:
        return (f"<p>Paid: {money(paid['paid_usd'])}<br>Yes said by {escape(paid['approved_by'])}, "
                f"{escape(paid['paid_at'])}.</p>")
    who = approver(claim)
    note = f"This is Priya Nair's own claim, so another manager, {who}, has to say yes. " if who != "Priya Nair" else ""
    if payable <= 0:
        return "<p>Nothing on this claim can be paid, so there is nothing to say yes to.</p>"
    return (f"<p>Nothing is paid yet. It waits for the manager, {escape(who)}. {escape(note)}</p>"
            f'<button type="button" id="yes" data-manager="{escape(who)}" data-seen="{escape(fingerprint)}">'
            f"Yes, pay {money(payable)}</button>")


def render(claim, lines, payable, paid, fingerprint):
    order = {"stop": 0, "ask": 1, "part": 2, "pay": 3}
    rows = [line_html(claim["lines"][d["line"] - 1], d) for d in sorted(lines, key=lambda d: (order[d["action"]], d["line"]))]
    return template().substitute(who=escape(f"{claim['employee']}: {claim['title']}"), headline=escape(headline(claim, lines)),
                                 lines="\n".join(rows), foot=foot(claim, payable, paid, fingerprint))


def refused(claim, text):
    return template().substitute(who=escape(f"{claim['employee']}: {claim['title']}"), headline="No decision is shown.",
                                 lines="", foot=f"<p>{escape(text)}</p>")

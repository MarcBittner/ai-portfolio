"""The one page to take along, as plain HTML for printing."""

from html import escape

from splitpicker.answer import dollars as money
from splitpicker.answer import join
from splitpicker.plan import PRICES, RULES


def stop_number(answers):
    """The monthly price of the new databases at which the move no longer saves anything."""
    p, best = answers.planner, answers.best
    after = p.split(best.moved)
    return p.today.rounded_total() - round(after.shared.total) - after.rounded_lines()["work"]


def steps(answers):
    best = answers.best
    names = join(answers._names(best.moved))
    new_price = sum(round(o.total) for o in best.own.values())
    quiet = join([f"{answers.quiet_hour(s)} ({answers.name(s)}'s local time)" for s in sorted(best.moved)])
    return [
        ("Try it on a copy",
         f"Clone the database and replay {names}'s busy day on the copy, on the server size priced above. "
         f"The new database is priced at {money(new_price)} a month. Stop if the trial prices it above "
         f"{money(stop_number(answers))} a month: from there on the move saves nothing.",
         "Delete the copy. Nothing in production has changed."),
        ("Copy and keep in step",
         "Create the new database and copy the client's tables with PostgreSQL logical replication. "
         "It carries row changes, not table definitions or sequences, so create the tables first and set the "
         "sequences at the switch. Updates and deletes need a primary key or another replica identity.",
         "Drop the subscription and the publication, then delete the new database."),
        ("Switch in the quiet hour",
         f"Stop writes, let the copy catch up, set the sequences and point the client's connection to the new "
         f"database at {quiet}.",
         "Point the connection back. The old rows are still there; copy over what was written since."),
        ("Compare and keep",
         f"Compare row counts and sums on both sides. Keep the old rows for {RULES['old_rows_kept_days']} days.",
         "Switch back while the old rows exist."),
        ("Drop the partition, take the smaller server",
         "Drop the client's partition in the shared database (do not only delete the rows), then change the "
         "shared database to the size and storage plan priced above. The storage saving starts here.",
         "Restore the partition from a snapshot taken before the drop, and change the size back."),
    ]


def wrong_if(answers):
    return [
        "Reads change after a split, because the memory is no longer shared. Nothing measures that beforehand.",
        "Processor power per serverless capacity unit is our assumption, not a published figure.",
        "Contracts for one or three years lower the fixed sizes and are not priced here. They can change the answer.",
        "Load that grows or moves to another hour changes the size needed. Measure again before each step.",
        "Backup storage, traffic between services and tax are left out.",
    ] + [answers.trial_line()[0] + " " + " ".join(answers.trial_line()[1])]


def _table(rows, total_label, total):
    body = "".join(
        f"<tr><td>{escape(r['what'])}<br><small>{escape(r['detail'])}</small></td><td>{money(r['amount'])}</td></tr>"
        for r in rows)
    return f"<table>{body}<tr><th>{total_label}</th><th>{money(total)}</th></tr></table>"


def html(answers):
    p, best = answers.planner, answers.best
    head, second = answers.headline()
    parts = [
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>Database split proposal</title>",
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">",
        "<style>body{font:14px/1.45 system-ui,sans-serif;max-width:46em;margin:2em auto;padding:0 1em}"
        "h1{font-size:1.35em}h2{font-size:1.1em;margin-top:1.4em}table{border-collapse:collapse;width:100%}"
        "td,th{border-bottom:1px solid #ccc;padding:4px 6px;text-align:left;vertical-align:top}"
        "td:last-child,th:last-child{text-align:right;white-space:nowrap}small{color:#555}</style></head><body>",
        "<h1>Proposal: which client gets its own database first</h1>",
        "<p><small>Made-up clients, loads and bills; real public unit prices "
        f"(AWS price file of {PRICES['published']}, {PRICES['region']}). US dollars a month.</small></p>",
        f"<h2>Decision</h2><p><strong>{escape(head)}</strong> {escape(second)}</p>",
        f"<p>{escape(answers.answer()['count'])}</p>",
        "<h2>Today's bill</h2>", _table(answers.lines(p.today), "Today", p.today.rounded_total()),
    ]
    if best.moved:
        one_time = round(p.one_time(best.moved))
        today = p.today.rounded_total()
        parts += [
            "<h2>New bill</h2>", _table(answers.lines(best), "After step 5", best.rounded_total()),
            f"<h2>One-time sum: {money(one_time)}</h2><p>One month with both databases side by side, a copy for "
            f"the trial and the old rows kept {RULES['old_rows_kept_days']} days. The first month costs "
            f"{money(today + one_time)}, more than today. The sum is earned back after "
            f"{p.weeks_to_earn_back(best.moved)} weeks of the lower bill. No saving is promised.</p>",
        ]
    parts.append("<h2>What could prove it wrong</h2><ul>")
    parts += [f"<li>{escape(w)}</li>" for w in wrong_if(answers)]
    parts.append("</ul>")
    if best.moved:
        parts.append("<h2>Five steps, each with a way back</h2><ol>")
        parts += [f"<li><strong>{escape(t)}.</strong> {escape(d)}<br><small>Way back: {escape(b)}</small></li>"
                  for t, d, b in steps(answers)]
        parts.append("</ol>")
    parts.append("</body></html>")
    return "".join(parts)

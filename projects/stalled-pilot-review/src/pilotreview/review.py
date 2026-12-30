import math

from .data import CLOUDS, PRICE_IN, PRICE_OUT

PLAN_WEEKS = 12
BUILD_COST_PER_WEEK = 6000.0


def proven_pct(correct, cases):
    """Lower end of the 95 % Wilson interval, in percent."""
    z = 1.96
    p = correct / cases
    centre = p + z * z / (2 * cases)
    spread = z * math.sqrt(p * (1 - p) / cases + z * z / (4 * cases * cases))
    return 100 * (centre - spread) / (1 + z * z / cases)


def money(f):
    review = f["review_minutes"] if f["human_review"] or f["takes_actions"] else 0.0
    saved = f["volume"] * max(f["minutes"] - review, 0) / 60 * f["rate"]
    model = f["volume"] * (f["tokens_in"] * PRICE_IN + f["tokens_out"] * PRICE_OUT) / 1e6
    return {"saved": round(saved), "model": round(model), "run": round(f["run_cost"]),
            "net": round(saved - model - f["run_cost"])}


def gates(f):
    measured = 100 * f["test_correct"] / f["test_cases"]
    low = proven_pct(f["test_correct"], f["test_cases"])
    if measured < f["target_pct"]:
        score = f"{measured:.0f} % measured, target {f['target_pct']:.0f} %."
    else:
        score = (f"{measured:.0f} % on {f['test_cases']} cases could be as low as {low:.0f} %, "
                 f"target {f['target_pct']:.0f} %.")
    proven = low >= f["target_pct"]
    if proven:
        score = f"At least {low:.0f} % on {f['test_cases']} cases, target {f['target_pct']:.0f} %."
    out = []

    def gate(key, title, ok, why, fix, weeks, who, after=()):
        out.append({"key": key, "title": title, "ok": bool(ok), "why": why, "fix": fix,
                    "weeks": weeks, "who": who, "after": list(after)})

    gate("owner", "A named business owner", f["owner"],
         "Someone owns the result." if f["owner"] else "Nobody can accept or stop it.",
         "Name the process owner and what they sign off", 1, "Sponsor")
    gate("baseline", "A measured baseline", f["baseline"],
         "Today's time and error rate are known." if f["baseline"] else "No before figure, so no result can be shown.",
         "Time and sample the work as it is done today", 2, "Consultant and process owner", ["owner"])
    gate("data", "Approved data access", f["data_approved"],
         "The source and its use are approved." if f["data_approved"] else "The pilot reads data nobody approved.",
         "Get written approval for the source and a service account", 3, "Data owner and security", ["owner"])
    gate("privacy", "Personal data protected", not f["personal_data"] or f["redaction"],
         "No personal data, or it is removed before the model." if not f["personal_data"] or f["redaction"]
         else "Personal data goes to the model as it is.",
         "Redact before the model call and test the redaction", 2, "Engineering and privacy", ["data"])
    gate("quality", "Quality proven on a test set", proven, score,
         "Grow the test set from real cases, fix the misses, run it on every change", 3,
         "Engineering and process owner", ["data"])
    needs_person = f["takes_actions"]
    gate("review", "A person approves what matters", f["human_review"] or not needs_person,
         "A person checks before anything changes." if f["human_review"]
         else ("It only drafts." if not needs_person else "It changes records with nobody approving."),
         "Queue every write for approval, with the evidence beside it", 2, "Engineering", ["owner"])
    gate("rollback", "A way back", f["rollback"],
         "It can be switched off and the old way used." if f["rollback"] else "No switch and no fallback.",
         "Add an off switch and write down the manual route", 1, "Engineering and process owner")
    gate("monitoring", "Watched in production", f["monitoring"],
         "Errors and quality are tracked." if f["monitoring"] else "A fall in quality would go unseen.",
         "Log each call, sample answers weekly, alert on errors", 2, "Engineering", ["quality"])
    gate("cost", "A spend limit", f["spend_cap"],
         "Spend is capped." if f["spend_cap"] else "A loop or a spike has no ceiling.",
         "Set a monthly cap and a per-request limit", 1, "Engineering")
    return out


def architecture(f, cloud):
    c = CLOUDS[cloud]
    parts, not_now = [], []
    if f["fixed_format"]:
        name = "Rules first, model for the leftovers"
        why = "The inputs have a fixed format, so most cases need no model."
        parts.append("A rules engine that handles every case it can decide")
        parts.append(f"{c['model']} for the cases the rules refuse, with a schema on the answer")
    elif f["needs_documents"]:
        name = "Retrieval over company documents (RAG)"
        why = "Answers depend on documents that change, so they are looked up, not trained in."
        parts.append(f"{c['search']} with keyword and vector search, filtered by the user's rights")
        parts.append(f"{c['model']} that answers only from the passages and cites them")
    else:
        name = "One model call with a checked answer"
        why = "Each item carries what is needed, so there is nothing to retrieve."
        parts.append(f"{c['model']} with a schema on the answer and a check before it is shown")
        not_now.append("A vector database: there is nothing to search")
    if f["takes_actions"]:
        parts.append("Tools the model can propose but not run: a person approves each write")
        parts.append("An allow list of actions, each one logged and reversible")
    else:
        not_now.append("An agent: nothing has to be changed in another system")
    if f["personal_data"]:
        parts.append("Redaction of personal data before the model call")
    parts += [f"{c['guard']} on input and output", f"{c['logs']} for calls, cost and errors",
              "A test set run in the build pipeline before every release"]
    not_now.append("Fine tuning: no evidence yet that prompting and retrieval fall short")
    return {"name": name, "why": why, "parts": parts, "not_now": not_now, "cloud": c["label"]}


def plan(blockers):
    end, rows = {}, []
    open_keys = {g["key"] for g in blockers}
    for g in blockers:
        start = 1 + max((end[k] for k in g["after"] if k in open_keys), default=0)
        end[g["key"]] = start + g["weeks"] - 1
        rows.append({"title": g["fix"], "who": g["who"], "start": start, "end": end[g["key"]]})
    release = max(end.values(), default=0) + 1
    rows.append({"title": "Release to one team, compare with the baseline, then widen",
                 "who": "Process owner", "start": release, "end": release + 1})
    return rows


def review(f, cloud="azure"):
    all_gates = gates(f)
    blockers = [g for g in all_gates if not g["ok"]]
    m = money(f)
    rows = plan(blockers)
    weeks = rows[-1]["end"]
    fix_cost = sum(g["weeks"] for g in blockers) * BUILD_COST_PER_WEEK
    payback = round(fix_cost / m["net"], 1) if m["net"] > 0 else None
    if m["net"] <= 0:
        verdict, line = "stop", "Stop: it would cost more each month than it saves."
    elif payback is not None and payback > 18:
        verdict, line = "stop", f"Stop: the repairs take {payback:.0f} months to pay back."
    elif blockers:
        n = len(blockers)
        verdict, line = "fix", f"Fix first: {n} thing{'s' if n > 1 else ''} block{'' if n > 1 else 's'} production."
    else:
        verdict, line = "ship", "Ready: nothing on this list blocks production."
    return {"verdict": verdict, "line": line, "gates": all_gates, "money": m,
            "fix_cost": round(fix_cost), "payback_months": payback, "weeks": weeks,
            "over_plan": weeks > PLAN_WEEKS, "plan": rows,
            "architecture": architecture(f, cloud)}


def note(pilot, r):
    m = r["money"]
    lines = [f"Decision note: {pilot['name']}", pilot["company"] + " (made-up data)", "",
             r["line"], "",
             (f"Value each month: ${m['saved']:,} of time saved, less ${m['model']:,} model cost "
             f"and ${m['run']:,} running cost = {'-' if m['net'] < 0 else ''}${abs(m['net']):,}.")]
    blockers = [g for g in r["gates"] if not g["ok"]]
    if r["verdict"] == "stop":
        lines += ["", "Ask: close this pilot and put the team on a case with more volume or less to repair."]
    else:
        if blockers:
            back = "" if r["payback_months"] is None else f", paid back in {r['payback_months']} months"
            lines += [f"Repairs: about ${r['fix_cost']:,}{back}.", "", "Open before release:"]
            lines += [f"- {g['title']}: {g['why']}" for g in blockers]
        over = f" That is past the {PLAN_WEEKS}-week plan." if r["over_plan"] else ""
        lines += ["", f"Design: {r['architecture']['name']} on {r['architecture']['cloud']}.",
                  f"Time to a first team using it: week {r['weeks']}.{over}",
                  "", "Ask: approve the repairs and name one owner." if blockers
                  else "Ask: approve the release to one team."]
    return "\n".join(lines)

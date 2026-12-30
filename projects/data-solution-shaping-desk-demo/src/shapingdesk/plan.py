"""Turns a client brief into a delivery recommendation. Fixed rules; every rate is an assumption shown on the page."""
import math

SOURCES = {"crm": ("CRM customer file", 1.5), "web": ("Web and app events", 3.0),
           "pos": ("Store sales", 2.0), "adlogs": ("Ad platform logs", 3.0)}
DESTINATIONS = {"platforms": ("Ad platform audiences", 1.5), "cleanroom": ("Clean room", 2.5),
                "crm": ("Back into the client's CRM", 1.0), "dashboard": ("Measurement dashboard", 2.0)}
FRESHNESS = {"monthly": (1, 0.0), "daily": (30, 0.0), "hourly": (720, 1.5), "streaming": (720, 4.0)}
SENSITIVITY = {"hashed": "Hashed identifiers only", "clear": "Names, emails and phones in clear",
               "health": "Health or other special category data"}
SHAPES = {"custom": ("Custom solution", 1.0), "repeatable": ("Repeatable capability", 1.35),
          "product": ("Data product", 1.8)}
CREDITS_PER_HOUR = {"XS": 1, "S": 2, "M": 4, "L": 8, "XL": 16}
MILLION_ROWS_PER_CREDIT_MINUTE = 0.15
MINUTES_PER_SOURCE = 4
DASHBOARD_CREDITS = 60


def shape_of(similar: int, freshness: str, sensitivity: str) -> tuple[str, list[str]]:
    special = freshness == "streaming" or sensitivity == "health"
    if similar >= 5 and not special:
        return "product", [f"{similar} other clients asked for the same thing, enough to carry a roadmap."]
    if similar >= 2:
        why = [f"{similar} other clients asked for something close, so build it once with per-client settings."]
        if similar >= 5:
            why.append("Not a product yet: streaming or special category data needs its own review per client.")
        return "repeatable", why
    return "custom", [f"Only {similar} other client asked for this. Build for this one and keep the parts separable."
                      if similar == 1 else "No other client has asked. Build for this one and keep the parts separable."]


def cost(records_m: float, freshness: str, credit_price: float, sources: list[str], destinations: list[str]) -> dict:
    runs = FRESHNESS[freshness][0]
    per_run = records_m / runs
    size = next((s for s, limit in (("XS", 5), ("S", 25), ("M", 100), ("L", 400)) if per_run <= limit), "XL")
    rate = CREDITS_PER_HOUR[size]
    if freshness == "streaming":
        hours = 730.0
    else:
        minutes = MINUTES_PER_SOURCE * len(sources) + per_run / (MILLION_ROWS_PER_CREDIT_MINUTE * rate)
        hours = min(730.0, runs * minutes / 60)
    credits = hours * rate + (DASHBOARD_CREDITS if "dashboard" in destinations else 0)
    storage_tb = records_m * 0.0004 * 12
    return {"warehouse": size, "runs": runs, "hours": round(hours, 1), "credits": round(credits, 1),
            "storage_tb": round(storage_tb, 2), "compute_usd": round(credits * credit_price),
            "storage_usd": round(storage_tb * 23)}


def architecture(sources: list[str], destinations: list[str], freshness: str, sensitivity: str) -> list[list[str]]:
    ingest = {"monthly": "Staged files loaded with COPY INTO", "daily": "Staged files loaded with COPY INTO",
              "hourly": "Snowpipe auto-ingest from cloud storage", "streaming": "Snowpipe Streaming"}[freshness]
    move = {"monthly": "One scheduled task chain", "daily": "Scheduled tasks with a failure alert",
            "hourly": "Dynamic tables with a one hour target lag", "streaming": "Dynamic tables with a minutes lag"}
    govern = "Masking policies and role-based access"
    if sensitivity == "health":
        govern += ", separate database, access review before any activation"
    elif sensitivity == "clear":
        govern += ", identifiers hashed before they leave"
    return [["Ingest", f"{ingest}: {', '.join(phrase(SOURCES[s][0]) for s in sources)}"],
            ["Transform", "Versioned SQL models with tests on keys, row counts and match rate"],
            ["Orchestrate", move[freshness]],
            ["Govern", govern],
            ["Activate", ", ".join(DESTINATIONS[d][0] for d in destinations)]]


def phrase(label: str) -> str:
    return label if label[:3] == "CRM" else label[0].lower() + label[1:]


def build(b: dict, proof: dict) -> dict:
    shape, why = shape_of(b["similar"], b["freshness"], b["sensitivity"])
    base = 2 + sum(SOURCES[s][1] for s in b["sources"]) + sum(DESTINATIONS[d][1] for d in b["destinations"])
    base += FRESHNESS[b["freshness"]][1] + (2 if b["sensitivity"] == "health" else 0)
    effort = round(base * SHAPES[shape][1], 1)
    weeks = math.ceil(effort / b["engineers"])
    money = cost(b["records_m"], b["freshness"], b["credit_price"], b["sources"], b["destinations"])
    risks = []
    if not proof["passes"]:
        risks.append(f"The proof test reaches {proof['precision']} % precision, under the {proof['target']:g} % "
                     "target. Do not quote a match rate yet.")
    if weeks > b["deadline_weeks"]:
        need = math.ceil(effort / b["deadline_weeks"])
        risks.append(f"{weeks} weeks of work against a {b['deadline_weeks']} week date: "
                     f"{need} engineers are needed, or less scope.")
    if b["freshness"] == "streaming":
        risks.append("Streaming keeps compute running all month. Ask what decision changes within minutes.")
    if b["sensitivity"] == "health":
        risks.append("Special category data: legal review comes before design, and some destinations may refuse it.")
    if "platforms" in b["destinations"] and b["sensitivity"] != "hashed":
        risks.append("Consent for advertising use must be on each record before it goes to an ad platform.")
    if not proof["passes"]:
        verdict = "Not ready to propose"
    elif weeks > b["deadline_weeks"]:
        verdict = "Propose a smaller first phase"
    else:
        verdict = "Ready to propose"
    names = ", ".join(phrase(SOURCES[s][0]) for s in b["sources"])
    goes = ", ".join(phrase(DESTINATIONS[d][0]) for d in b["destinations"])
    match = (f"In a test on sample records we linked {proof['coverage']:g} of every 100 customers, and "
             f"{proof['precision']:g} of every 100 links were the right person."
             if proof["passes"] else
             "Our first test linked too many wrong people, so we will tighten the matching before we give a figure.")
    summary = (f"We would bring your {names} together, work out which records belong to the same customer, and send "
               f"the result to {goes}, refreshed {b['freshness'].replace('streaming', 'continuously')}. {match} "
               f"We plan on about {weeks} weeks.")
    questions = ["Which single decision or campaign does this change first?",
                 "Who owns consent for these records, and where is it stored?",
                 "What match rate do you get today, and how was it measured?"]
    if "cleanroom" in b["destinations"]:
        questions.append("Which clean room does your media partner already use?")
    return {"verdict": verdict, "shape": SHAPES[shape][0], "why": why, "effort_weeks": effort, "weeks": weeks,
            "cost": money, "monthly_usd": money["compute_usd"] + money["storage_usd"],
            "architecture": architecture(b["sources"], b["destinations"], b["freshness"], b["sensitivity"]),
            "risks": risks, "summary": summary, "questions": questions}

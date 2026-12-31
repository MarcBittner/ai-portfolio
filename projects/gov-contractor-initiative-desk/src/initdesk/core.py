"""The screen and the funding order. A simplified screen for discussion, not a CMMC assessment."""

from __future__ import annotations

MOVE_BUILD = 25_000
MOVE_RUN = 9_000
ON_TRACK = 70

PLACES = {"enclave": "inside the protected enclave", "commercial": "in the commercial cloud",
          "outside": "at an outside AI service"}


def money(i: dict) -> dict:
    moved = bool(i.get("moved"))
    build = i["build"] + (MOVE_BUILD if moved else 0)
    run = i["run"] + (MOVE_RUN if moved else 0)
    year = i["hours"] * 12 * i["rate"]
    return {"spend": build + run, "year_value": year, "net": year - build - run}


def gaps(i: dict) -> list[str]:
    out = []
    if i["cui"] and i["place"] != "enclave" and not i.get("moved"):
        out.append(f"Controlled data would be processed {PLACES[i['place']]}. Move it into the enclave.")
    if i["cui"] and not i["mfa"]:
        out.append("Turn on multi-factor sign-in.")
    if i["cui"] and not i["logging"]:
        out.append("Keep an audit log of every read and change.")
    if not i["review"]:
        out.append("Name the person who checks the output before it is used.")
    return out


def evaluate(ideas: list[dict], budget: int) -> dict:
    rows = []
    for i in ideas:
        rows.append({**i, **money(i), "gaps": gaps(i)})
    rows.sort(key=lambda r: (bool(r["gaps"]), -r["net"] / max(r["spend"], 1)))
    left = budget
    for r in rows:
        outside = r["cui"] and r["place"] != "enclave" and not r.get("moved")
        if r["gaps"]:
            r["decision"] = "Blocked" if outside else "Fix first"
            r["why"] = " ".join(r["gaps"])
        elif r["net"] <= 0:
            r["decision"], r["why"] = "Do not fund", "Costs more in the first year than the hours it saves."
        elif r["spend"] > left:
            r["decision"], r["why"] = "Next round", f"Passes, but ${r['spend']:,} does not fit the ${left:,} left."
        else:
            left -= r["spend"]
            r["decision"], r["why"] = "Fund now", f"Passes and returns ${r['net']:,} more than it costs in year one."
        r["result"] = result(r)
    funded = [r for r in rows if r["decision"] == "Fund now"]
    totals = {"budget": budget, "spent": budget - left, "value": sum(r["year_value"] for r in funded),
              "funded": len(funded), "held": sum(bool(r["gaps"]) for r in rows)}
    return {"ideas": rows, "totals": totals, "brief": brief(rows, totals)}


def result(r: dict) -> dict | None:
    if r["decision"] != "Fund now" or r.get("measured") is None:
        return None
    pct = round(100 * r["measured"] / r["hours"]) if r["hours"] else 0
    call = "Expand to the next contract" if pct >= ON_TRACK else "Stop or fix before spending more"
    return {"percent": pct, "call": call}


def brief(rows: list[dict], t: dict) -> str:
    lines = ["Technology investment brief (sample data)",
             (f"Funded: {t['funded']} ideas, ${t['spent']:,} of ${t['budget']:,}, "
              f"expected value ${t['value']:,} a year.")]
    for r in rows:
        if r["decision"] == "Fund now":
            got = r["result"]
            tail = f" Measured {got['percent']}% of promise: {got['call'].lower()}." if got else " Not measured yet."
            lines.append(f"- {r['title']} ({r['area']}): ${r['spend']:,}.{tail}")
    lines.append(f"Held for security: {t['held']}.")
    lines += [f"- {r['title']}: {r['why']}" for r in rows if r["gaps"]]
    return "\n".join(lines)

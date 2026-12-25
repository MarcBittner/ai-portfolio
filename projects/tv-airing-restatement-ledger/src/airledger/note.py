"""The note that goes to the client with a corrected report. A model may word it; the figures come from the ledger."""
import json
import os
import re

import httpx

RULES = """You write a short note to an advertiser whose weekly TV spend report has been corrected.
Use only the facts given as JSON. Under 120 words, plain text, no greeting names, no headings, no apology speech.
Say the old total, the new total and the difference, then each change with its cause and its dollar amount.
Write dollar amounts exactly as they appear in the facts. Add no other number, reason or promise."""


def dollars(cents: int, sign: bool = False) -> str:
    whole, part = divmod(abs(cents), 100)
    mark = ("+" if cents > 0 else "-" if cents < 0 else "") if sign else "-" if cents < 0 else ""
    return f"{mark}${whole:,}" + (f".{part:02d}" if part else "")


def facts(view: dict) -> dict:
    """One change per order line and cause. What a later message took back again is left out: the client never saw it."""
    base, now, net = view["base"], view["now"], {}
    for s in view["steps"]:
        for m in s["moves"]:
            c = net.setdefault((s["about"], m["line"]), {"rate": m["rate"][0], "spots": 0, "cents": 0})
            c |= {"cause": s["title"], "now": m["rate"][1], "on": m["spots"][1],
                  "spots": c["spots"] + m["spots"][1] - m["spots"][0], "cents": c["cents"] + m["cents"]}
    changes = []
    for (_, line), c in net.items():
        what = []
        if n := c["spots"]:
            what.append(f"{abs(n)} paid spot{'' if abs(n) == 1 else 's'} {'more' if n > 0 else 'fewer'}")
        if c["rate"] != c["now"] and c["rate"] and c["now"]:
            what.append(f"rate {dollars(c['rate'])} to {dollars(c['now'])} on {c['on']} spot{'' if c['on'] == 1 else 's'}")
        if what or c["cents"]:
            changes.append({"cause": c["cause"], "line": line, "change": ", ".join(what) or "amount changed",
                            "amount": dollars(c["cents"], sign=True)})
    return {"old_version": f"version {base['version']}", "old_total": dollars(base["cents"]), "new_total": dollars(now["cents"]),
            "difference": dollars(now["cents"] - base["cents"], sign=True), "changes": changes}


def template(f: dict) -> str:
    rows = [f"- {c['cause']}: {c['line']}, {c['change']}, {c['amount']}" for c in f["changes"]]
    return "\n".join([(f"The spend report for this campaign has been corrected. The total was {f['old_total']} and is now "
                      f"{f['new_total']} ({f['difference']})."), "", f"What changed since {f['old_version']}:", *rows])


def faults(text: str, f: dict) -> list[str]:
    """What stops a model's note from being shown."""
    out = []
    if not text.strip() or len(text) > 1500:
        out.append("it was empty or too long")
    # A sign is not compared: "down $590" and "-$590" say the same.
    amounts = r"\$\s?\d[\d,]*(?:\.\d+)?"
    known = {x.replace(" ", "") for x in re.findall(amounts, json.dumps(f))}
    said = [x.replace(" ", "").rstrip(",") for x in re.findall(amounts, text)]
    if wrong := sorted(set(said) - known):
        out.append(f"it named {', '.join(wrong)}, which is not in the ledger")
    figures = set(re.findall(r"\d+", json.dumps(f)))
    if loose := sorted(set(re.findall(r"\d+", re.sub(amounts, " ", text))) - figures):
        out.append(f"it used the figure {', '.join(loose)}, which is not in the ledger")
    for name in ("old_total", "new_total", "difference"):
        if f[name].lstrip("+-") not in said:
            out.append(f"it left out the {name.replace('_', ' ')}")
    if missing := sorted({c["line"] for c in f["changes"]} - set(re.findall(r"[\w-]+", text))):
        out.append(f"it left out {', '.join(missing)}")
    return out


async def write(f: dict) -> dict:
    plain, base = template(f), os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return {"text": plain, "source": "template", "why": "No model is connected."}
    key = os.environ.get("LLM_API_KEY", "")
    ask = {"model": os.environ.get("LLM_MODEL", "default"), "temperature": 0.2, "max_tokens": 400,
           "messages": [{"role": "system", "content": RULES}, {"role": "user", "content": json.dumps(f)}]}
    url = base + ("" if base.endswith("/chat/completions") else "/chat/completions" if base.endswith("/v1") else "/v1/chat/completions")
    try:
        async with httpx.AsyncClient(timeout=float(os.environ.get("LLM_TIMEOUT", "25"))) as client:
            r = await client.post(url, json=ask, headers={"Authorization": f"Bearer {key}"} if key else {})
            r.raise_for_status()
            text = r.json()["choices"][0]["message"]["content"].strip()
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return {"text": plain, "source": "template", "why": "The model did not answer."}
    if found := faults(text, f):
        return {"text": plain, "source": "template", "why": f"The model's note was thrown away: {found[0]}."}
    return {"text": text, "source": "model", "why": "Each dollar amount in it was checked to be in the ledger. The wording was not checked, so read it first."}

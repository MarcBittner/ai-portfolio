"""Executive brief drafting. The model writes the page; code checks every figure against the deal sheet."""
import json
import os
import re
import urllib.request

PERSONAS = {
    "finance": ("Chief financial officer", ("value", "payback", "earlier")),
    "operations": ("Chief operating officer", ("live", "campus", "modules")),
    "power": ("Head of power and sites", ("power", "site", "modules")),
}
SYSTEM = ("You write a short brief from a seller to one executive about factory-built AI compute modules on their site. "
          "Nothing is built yet: this is a proposal. Use only the facts given. Copy figures exactly as written and add no other numbers. "
          "Lead with what this reader cares about, end with one next step. Plain words, under 120 words.")


def facts(v: dict) -> dict[str, str]:
    s, site, d = v["sizing"], v["site"], v["deal"]
    return {
        "site": f"{site['name']} has {site['mw']} MW; {site['power'].lower()}",
        "modules": f"{v['modules']} modules draw {s['mw_used']} MW and hold {s['gpus']:,} GPUs",
        "live": f"First compute in {s['factory_months']} months",
        "campus": f"A conventional campus build takes {s['campus_months']} months",
        "earlier": f"Starting {s['months_saved']} months earlier is worth ${s['earlier_margin_musd']:,}M of margin",
        "payback": f"Payback in {s['payback_months']} months at planning prices",
        "value": f"Contract value ${d['value_musd']:,}M",
        "power": f"Power at ${site['usd_mwh']} per MWh",
    }


def numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".").removesuffix(".0") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def problem(text: str, sheet: str) -> str:
    low = text.lower()
    if re.search(r"\b(installed|operational|already|we have (built|developed|deployed))\b", low):
        return "Model draft spoke as if the modules were already built"
    saved = re.search(r"Starting (\d+) months earlier", sheet)
    claimed = re.findall(r"(\d+) months (?:earlier|sooner|faster)", low)
    if saved and any(n != saved[1] for n in claimed):
        return "Model draft misstated how many months are saved"
    extra = sorted(numbers(text) - numbers(sheet))
    if extra:
        return f"Model draft used figures that are not on the deal sheet: {', '.join(extra)}"
    if not numbers(text):
        return "Model draft gave no figures"
    if len(text.split()) > 170:
        return "Model draft ran too long"
    return ""


def template(v: dict, persona: str) -> str:
    title, keys = PERSONAS[persona]
    sheet = facts(v)
    lines = "\n".join(f"- {sheet[k]}." for k in keys)
    step = v["next_steps"][0]["action"].lower() if v["next_steps"] else "agree the signature date"
    return f"For the {title.lower()}, {v['name']}\n\n{lines}\n\nNext step: {step}."


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 260}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "ai-factory-pursuit-desk"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def brief(v: dict, persona: str, visitor: str = "", chat=gateway) -> dict:
    sheet = "\n".join(facts(v).values())
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            prompt = f"Reader: {PERSONAS[persona][0]} at {v['name']}\nFacts:\n{sheet}"
            text, label = chat(SYSTEM, prompt, visitor)
            reason = problem(text, f"{sheet}\n{v['name']}")
            if not reason:
                return {"text": text, "source": label, "checked": "Every figure in this draft is on the deal sheet"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(v, persona), "source": "Standard brief (no model)", "checked": reason}

"""The letter to the provider. Wording may come from a model; every case and figure must come from the audit."""
import re
from datetime import date

from .ai import FAILURES, Chat, NoModel

SYSTEM = ("You write a short, firm and polite letter from a security operations manager to a managed detection provider "
          "about its monthly service report. Use only the facts given. Give each contested case its own line that starts "
          "with '- ' and the case id, and use only that case's figures there. Say which case was reported as missed but "
          "was in fact met. State the credit and the date. Ask for evidence they hold. Do not mention contract "
          "termination, motives, personal data or legal questions. No heading, no placeholder. Under 350 words.")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
ACCUSING = re.compile(r"\b(lied|lying|lies|fraud\w*|dishonest\w*|falsif\w+|deliberate\w*|hid|hiding|conceal\w*|terminat\w+"
                      r"|lawsuit|lawyers?)\b", re.IGNORECASE)
FOR_LEGAL = re.compile(r"\b(member data|patients?|hipaa|breach\w*|personal data|notif\w+|regulators?)\b", re.IGNORECASE)


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def _claim(c: dict) -> str:
    """What failed, said to the provider. A clock that was met is left out."""
    keep = [w["text"] for i, w in enumerate(c["why"])
            if not (i == 0 and c["triage"]["met"]) and not w["text"].startswith("Raised")
            and not (w["text"].startswith("We were told") and c["escalate"]["met"])]
    return re.sub(r"\bThey\b", "You", " ".join(keep))


def facts(r: dict) -> dict:
    t = r["totals"]
    return {
        "contested": {c["id"]: f"{c['alert_type']}, {c['severity']}. {_claim(c)}"
                      for c in r["cases"] if c["outcome"] == "contest"},
        "favour": [c["id"] for c in r["cases"] if c["outcome"] == "in_their_favour"],
        "all_ids": [c["id"] for c in r["cases"]],
        "summary": f"You reported {t['reported_percent']:g}% of {t['cases']} cases in time. "
                   f"By the contract clock it is {t['contract_percent']:g}%.",
        "credit": (f"This comes to a service credit of {t['credit']:,.0f} {t['currency']} "
                   f"({t['credit_percent']:g}% of the monthly fee). The contract lets us claim it until "
                   f"{_day(t['claim_by'])}."
                   if t["credit"] else "No further service credit follows, but the report should be corrected."),
        "credit_figure": f"{t['credit']:,.0f}" if t["credit"] else "",
    }


def template(f: dict) -> str:
    lines = "\n".join(f"- {cid}: {text}" for cid, text in f["contested"].items())
    favour = ""
    if f["favour"]:
        several = len(f["favour"]) > 1
        favour = (f"\n\nIn your favour: {', '.join(f['favour'])} {'were' if several else 'was'} reported as missed. "
                  f"By the contract clock {'they were' if several else 'it was'} in time, and we count it that way.")
    return (f"Hello,\n\n{f['summary']} We ask you to correct these cases:\n\n{lines}{favour}\n\n{f['credit']}\n\n"
            "If you hold a record that shows otherwise, such as a call log or a question we received, please send the time "
            "and the reference. We will check it against ours and withdraw the case if they agree.\n\n"
            "Security operations")


def _numbers(text: str) -> set[str]:
    return {n.rstrip(",").replace(",", "") for n in NUMBER.findall(text)}


def problem(text: str, f: dict) -> str:
    if m := ACCUSING.search(text):
        return f"The draft said \"{m[0]}\""
    if m := FOR_LEGAL.search(text):
        return f"The draft said \"{m[0]}\", which goes to Legal before it goes to the provider"
    ids = "|".join(re.escape(i) for i in sorted(f["all_ids"], key=len, reverse=True))
    any_id = re.compile(rf"(?<![\w-])(?:{ids})(?![\w-])")
    named = set(any_id.findall(text))
    if stray := sorted(named - {*f["contested"], *f["favour"]}):
        return f"The draft named {stray[0]}, which is not contested"
    if missing := [cid for cid in f["contested"] if cid not in named]:
        return f"The draft left out {', '.join(missing)}"
    general = _numbers(f"{f['summary']} {f['credit']}") | {str(len(f["contested"]))}
    figures = {cid: _numbers(f["contested"].get(cid, "")) for cid in named}
    for line in text.splitlines():
        here = any_id.findall(line)
        # On a line about several cases only a figure they share is safe: nothing says whose it is.
        allowed = set.intersection(*(figures[cid] for cid in here)) if here else general
        for n in NUMBER.findall(any_id.sub(" ", line)):
            if n.rstrip(",").replace(",", "") not in allowed:
                return f"The draft gave {n.rstrip(',')}{' for ' + here[0] if here else ''}, which is not in the audit"
    if f["credit_figure"] not in text:
        return f"The draft left out the credit of {f['credit_figure']}"
    return ""


def write(f: dict, chat: Chat) -> dict:
    prompt = "\n".join([f["summary"], "Contested cases:", *(f"- {k}: {v}" for k, v in f["contested"].items()),
                        f"Reported as missed but met: {', '.join(f['favour']) or 'none'}", f["credit"]])
    try:
        text, source = chat(SYSTEM, prompt)
        note = problem(text, f)
        if not note:
            return {"text": text, "source": source, "note": "The cases it names and the figures it gives in digits match the audit."}
        note += f". The draft by {source} was refused."
    except NoModel:
        note = "No model is connected."
    except FAILURES:
        note = "The model did not answer."
    return {"text": template(f), "source": "Plain letter (no model)", "note": note}

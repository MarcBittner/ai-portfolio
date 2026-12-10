"""Blameless post-incident review: a model may write it, code decides whether it can be filed."""
import re

from radoncall import gateway
from radoncall.diagnose import diagnose
from radoncall.incidents import Incident

# Synthetic message; every identifier is invented.
HL7_SAMPLE = "\r".join([
    "MSH|^~\\&|RIS|SITE_B|REPORTAI|CLOUD|202612090712||ORU^R01|MSG00042|P|2.5.1",
    "PID|1||MRN4471902^^^SITE_B||Quillfeather^Maren||19610314|F",
    "OBR|1|ORD88121|ACC20261209117|71250^CT CHEST WO CONTRAST",
    "OBX|1|TX|FINDINGS||6 mm nodule in the right upper lobe.||||||F",
])
PHI = ["Quillfeather", "Maren", "MRN4471902", "ACC20261209117", "19610314"]
PHI_PATTERN = re.compile(r"\b(MRN\s?\d{4,}|ACC\d{6,}|(19|20)\d{6})\b", re.I)
BLAME = ["should have", "human error", "careless", "forgot", "failed to", "fault", "mistake by",
         "negligen", "the engineer", "whoever", "blame"]
OWNERS = ["platform", "ml-serving", "integrations"]


def redact(message: str) -> str:
    out = []
    for seg in message.split("\r"):
        f = seg.split("|")
        if f[0] == "PID":
            for i in (3, 5, 7):
                if i < len(f):
                    f[i] = "[removed]"
        if f[0] == "OBR" and len(f) > 3:
            f[3] = "[removed]"
        out.append("|".join(f))
    return "\r".join(out)


def facts(inc: Incident) -> str:
    d = diagnose(inc)
    lines = [f"Incident {inc.id}: {inc.title}.",
             f"Impact: {inc.delayed_studies} studies delayed over {inc.minutes} minutes.",
             f"Cause: {d['cause_name']}."]
    lines += [f"{e['id']} {e['time']} {e['text']}" for e in d["events"]]
    lines += [f"Response: {d['action']['title']}.", f"Owning team: {inc.team}."]
    return "\n".join(lines)


def template(inc: Incident) -> str:
    d = diagnose(inc)
    first, second = d["events"][0], d["events"][1]
    proven = d["cause"] != "unproven"
    return "\n".join([
        f"What happened: {inc.title.lower()}. {inc.delayed_studies} studies were delayed over {inc.minutes} minutes.",
        f"Why: {d['cause_name']} [{first['id']}] [{second['id']}]." if proven else
        f"Why: not established. What is known: [{first['id']}] [{second['id']}].",
        f"Response: {d['action']['title']}.",
        "What made it possible: no automated check caught this before reports were already late."
        if proven else "What made it possible: not yet known; the evidence we keep is too thin to say.",
        f"Action: the {inc.team} team adds an automated check for this condition and tests it in a drill."
        if proven else f"Action: the {inc.team} team adds scheduler event logging so the next blip can be explained.",
    ])


def check(inc: Incident, text: str) -> list[dict]:
    low = text.lower()
    leaked = [p for p in PHI if p.lower() in low] + [m.group(0) for m in PHI_PATTERN.finditer(text)]
    blame = [w for w in BLAME if w in low]
    ids = {e["id"] for e in diagnose(inc)["events"]}
    cited = set(re.findall(r"\bE\d+\b", text))
    source = facts(inc)
    known = set(re.findall(r"\d+", source))
    scrubbed = PHI_PATTERN.sub(" ", text)
    invented = sorted({n for n in re.findall(r"(?<![A-Za-z\d])\d+(?![\d])", scrubbed) if n not in known})
    return [
        {"rule": "No patient identifiers", "passed": not leaked,
         "detail": f"found {len(set(leaked))} identifier(s)" if leaked else "none found"},
        {"rule": "Blameless: about the system, not a person", "passed": not blame,
         "detail": "blaming phrases: " + ", ".join(blame) if blame else "no blaming phrases"},
        {"rule": "Cites the timeline", "passed": len(cited) >= 2 and cited <= ids,
         "detail": "cites " + (", ".join(sorted(cited)) or "nothing") + ("" if cited <= ids else " (unknown event)")},
        {"rule": "No invented figures", "passed": not invented,
         "detail": "not in the evidence: " + ", ".join(invented) if invented else "every figure is in the evidence"},
        {"rule": "An action with an owning team", "passed": "action" in low and any(o in low for o in OWNERS),
         "detail": "owner named" if any(o in low for o in OWNERS) else "no owning team"},
    ]


def verdict(inc: Incident, text: str) -> dict:
    checks = check(inc, text)
    return {"text": text, "checks": checks, "can_file": all(c["passed"] for c in checks)}


SYSTEM = ("You write short blameless post-incident reviews. Use only the facts given. Five lines starting "
          "'What happened:', 'Why:', 'Response:', 'What made it possible:', 'Action:'. Cite at least two "
          "events by id like [E1]. Name the owning team in the Action line. Never blame a person.")


def model_draft(inc: Incident, visitor: str) -> dict:
    try:
        text, tier, label = gateway.chat(SYSTEM, facts(inc), visitor, max_tokens=220)
    except gateway.GatewayError as e:
        return {**verdict(inc, template(inc)), "source": f"built-in template (no model: {e})"}
    return {**verdict(inc, text.strip()), "source": f"model, {tier} tier {label}".strip()}


def blaming_example(inc: Incident) -> str:
    return (f"What happened: {inc.title.lower()}. About 5000 studies were delayed for patient Quillfeather (MRN4471902).\n"
            "Why: human error. The engineer on call should have noticed sooner and failed to act.\n"
            "Action: be more careful next time.")

"""Records and bills chaser. A model may suggest provider names; code decides what is missing."""
import json
import os
import re
import urllib.request
from datetime import date

from .files import TODAY, closed_files

SUFFIX = r"(?:Hospital|Clinic|Imaging|Ambulance|Therapy|Pharmacy|Urgent Care|Orthopedics|Chiropractic|Radiology)"
NAME = re.compile(rf"\b(?:[A-Z][A-Za-z']+ ){{1,3}}{SUFFIX}\b")
NOT_SEEN = re.compile(r"never went|did not go|didn't go|cancell?ed|declined", re.IGNORECASE)
STALE_DAYS = 30
SYSTEM = ("List every medical provider business named in the note, one per line, exactly as written. "
          "Names only. No people, no commentary.")


def rule_names(note: str) -> list[str]:
    return list(dict.fromkeys(m.group(0) for m in NAME.finditer(note)))


def model_names(note: str, visitor: str = "") -> tuple[list[str], str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": note}],
                         "max_tokens": 120}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "firm-agent-blueprint"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    lines = d["choices"][0]["message"]["content"].splitlines()
    names = [re.sub(r"^[\s\-*\d.)]+", "", x).strip() for x in lines]
    return names, d.get("x_label") or d.get("x_tier") or "language model"


def accept(name: str, note: str) -> bool:
    """A suggested name counts only if it is in the note word for word and reads like a business."""
    return bool(NAME.fullmatch(name)) and name in note


def seen(name: str, note: str) -> bool:
    mentions = [s for s in re.split(r"(?<=[.!?])\s+", note) if name in s]
    return not all(NOT_SEEN.search(s) for s in mentions)


def chaser(provider: str, needed: list[str], matter: str) -> str:
    wanted = " and ".join("itemised bills" if k == "bill" else "treatment records" for k in needed)
    return (f"To {provider}, records department\nRe: {matter}\n\nPlease send the {wanted} for our client for all "
            "dates of service since the incident. A signed authorisation is enclosed.\n\nThank you.")


def reconcile(matter: dict, extra: list[str] | None = None) -> list[dict]:
    note = matter["note"]
    named = rule_names(note) + [n for n in extra or [] if accept(n, note)]
    on_file = [d["provider"] for d in matter["documents"]] + [r["provider"] for r in matter["requests"]]
    out = []
    for provider in dict.fromkeys(named + on_file):
        if provider not in on_file and not seen(provider, note):
            out.append({"provider": provider, "status": "not treated", "needed": [], "waiting_days": None})
            continue
        have = {d["kind"] for d in matter["documents"] if d["provider"] == provider}
        needed = [k for k in ("records", "bill") if k not in have]
        if provider.endswith(("Ambulance", "Pharmacy")):
            needed = [k for k in needed if k == "bill"]
        waits = [(TODAY - date.fromisoformat(r["sent"])).days for r in matter["requests"]
                 if r["provider"] == provider and r["kind"] in needed]
        requested = {r["kind"] for r in matter["requests"] if r["provider"] == provider}
        if not needed:
            status = "complete"
        elif any(k not in requested for k in needed):
            status = "not requested"
        elif max(waits) > STALE_DAYS:
            status = "overdue"
        else:
            status = "waiting"
        out.append({"provider": provider, "status": status, "needed": needed,
                    "waiting_days": max(waits, default=None)})
    return out


def run(matter: dict, visitor: str = "", ask=model_names) -> dict:
    found, source = [], "Name rules only (no model)"
    if ask is not model_names or os.environ.get("LLM_GATEWAY_URL"):
        try:
            found, source = ask(matter["note"], visitor)
        except (OSError, RuntimeError, KeyError, ValueError):
            source = "Name rules only (model unavailable)"
    rows = reconcile(matter, found)
    by_rules = set(rule_names(matter["note"]))
    drafts = [chaser(r["provider"], r["needed"], matter["title"]) for r in rows
              if r["status"] in ("not requested", "overdue")]
    return {
        "source": source,
        "added_by_model": sorted({n for n in found if accept(n, matter["note"])} - by_rules),
        "rejected_from_model": sorted({n for n in found if n and not accept(n, matter["note"])}),
        "providers": rows,
        "ready": all(r["status"] in ("complete", "not treated") for r in rows),
        "billed": sum(d["amount"] or 0 for d in matter["documents"]),
        "drafts": drafts,
    }


def check_closed_files() -> dict:
    files = closed_files()
    rows, caught, missed, false, dollars, dollars_all = [], 0, 0, 0, 0, 0
    for f in files:
        flagged = {r["provider"] for r in reconcile(f) if r["needed"]}
        left = f["left_out"]
        hit, miss, wrong = flagged & set(left), set(left) - flagged, flagged - set(left)
        caught, missed, false = caught + len(hit), missed + len(miss), false + len(wrong)
        dollars += sum(left[p] for p in hit)
        dollars_all += sum(left.values())
        if miss or wrong or hit:
            rows.append({"file": f["id"], "caught": sorted(hit), "missed": sorted(miss), "false_alarm": sorted(wrong),
                         "note": f["note"]})
    return {"files": len(files), "gaps": caught + missed, "caught": caught, "missed": missed, "false_alarms": false,
            "dollars_caught": dollars, "dollars_left_out": dollars_all, "rows": rows}

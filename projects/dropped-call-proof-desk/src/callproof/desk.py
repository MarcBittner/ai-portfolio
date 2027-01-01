"""The six tickets: their evidence, their verdicts, and what a change of settings does to them."""

from collections import OrderedDict
from functools import lru_cache

from .diagnose import Evidence, diagnose
from .papers import change_text, desk_note, record_text
from .settings import PPS, Settings, risks
from .simulate import BY_ID, CALLS, run

KINDS = ("outside", "sbc", "firewall", "contacts", "flow")
NAMES = {
    "sbc_contact": "Contact address on the Lakeside trunk", "fw_sip_sources": "Carrier addresses that may reach SIP",
    "sbc_rtp": "SBC audio ports", "fw_rtp": "Audio ports the firewall lets in",
    "udp_flood_pps": "UDP flood limit, packets a second", "flow_on_error": "If the member lookup fails, go to",
}
WORDS = {"private": "private, 10.20.0.5", "public": "public, 203.0.113.10", "disconnect": "Disconnect", "queue": "Member services queue"}
TOUCHES = {"overlap": {"sbc_rtp", "fw_rtp"}, "ports": {"sbc_rtp"}, "flood": {"udp_flood_pps"}, "strangers": {"fw_sip_sources"}}


@lru_cache(maxsize=24)
def evidence(ticket: str, settings: Settings) -> Evidence:
    return run(BY_ID[ticket], settings)


@lru_cache(maxsize=120)
def _verdict(ticket: str, settings: Settings) -> dict:
    return diagnose(evidence(ticket, settings))[0]["verdict"]


def verdict(ticket: str, settings: Settings) -> dict:
    return _verdict(ticket, settings.model_copy(update={"peak_calls": 1}))


def open_call(ticket: str, settings: Settings, leave_out: frozenset[str]) -> dict:
    spec = BY_ID[ticket]
    full = evidence(ticket, settings.model_copy(update={"peak_calls": 1}))
    kept = Evidence(**{k: (None if k in ("outside", "sbc") else "") if k in leave_out else getattr(full, k) for k in KINDS})
    call = diagnose(kept)[0]
    call["fix_settings"] = proposal(call["proposal"], settings)
    return {**call, "paper": record_text(call, f"ticket {spec.ticket}"), "note": desk_note(call, spec.ticket)}


def proposal(hint: dict, settings: Settings) -> dict:
    """Turn what the evidence asks for into values for the form."""
    out: dict = {}
    for key, value in hint.items():
        if key == "fw_sip_sources":
            out[key] = f"{settings.fw_sip_sources}, {value}"
        elif key == "audio_port":
            if settings.fw_rtp_low + 1000 < settings.sbc_rtp_high <= settings.fw_rtp_high:
                out["sbc_rtp_low"] = settings.fw_rtp_low
            else:
                out |= {"sbc_rtp_low": settings.fw_rtp_low, "sbc_rtp_high": settings.fw_rtp_high}
        elif key == "udp_flood_pps":
            out[key] = max(settings.peak_calls, 60) * PPS
        else:
            out[key] = value
    return out


def shown(settings: Settings) -> OrderedDict[str, str]:
    s = settings
    return OrderedDict(
        sbc_contact=WORDS[s.sbc_contact], fw_sip_sources=s.fw_sip_sources, sbc_rtp=f"{s.sbc_rtp_low} to {s.sbc_rtp_high}",
        fw_rtp=f"{s.fw_rtp_low} to {s.fw_rtp_high}", udp_flood_pps=f"{s.udp_flood_pps:,}", flow_on_error=WORDS[s.flow_on_error])


def review(settings: Settings) -> dict:
    today = Settings(peak_calls=settings.peak_calls)
    old, new = shown(today), shown(settings)
    changed = [k for k in old if old[k] != new[k]]
    tickets = []
    for spec in CALLS:
        before, after = verdict(spec.id, today), verdict(spec.id, settings)
        if after["status"] == "clean":
            result, text = "fixed", "fixed, the call runs to its normal end"
        elif after["rule"] != before["rule"] and before["owner"] != "none":
            result, text = "worse", f"fails in a new way: {after['title']}"
        elif after["owner"] in ("carrier", "connect"):
            result, text = "theirs", f"not ours to repair: {after['title']}"
        else:
            result, text = "same", f"still fails: {after['title']}"
        tickets.append({"id": spec.id, "ticket": spec.ticket, "title": spec.title, "told": spec.told, "line": spec.line,
                        "at": spec.start + "Z", "before": _brief(before), "after": _brief(after),
                        "result": result, "result_text": text})
    was = {r["id"]: r["ok"] for r in risks(today)}
    found = risks(settings)
    for r in found:
        r["blocks"] = not r["ok"] and (was[r["id"]] or bool(TOUCHES[r["id"]] & set(changed)))
    stops = [f"{t['title']}: {t['result_text']}." for t in tickets if t["result"] == "worse"]
    stops += [f"{r['name']}: {r['text']}" for r in found if r["blocks"]]
    fixed = sum(t["result"] == "fixed" for t in tickets)
    ours = sum(t["result"] in ("same", "worse") for t in tickets)
    if not changed:
        state, headline = "none", "No change yet. These are the settings of today."
    elif stops:
        state, headline = "hold", "Do not make this change yet."
    elif not fixed:
        state, headline = "hold", "This change repairs nothing."
    else:
        state = "go"
        headline = f"Ready for change control: it repairs {fixed} of {len(tickets)} tickets."
    rest = []
    if changed and ours:
        rest.append(f"{ours} ticket{'s' if ours > 1 else ''} of ours still open.")
    if changed and any(t["result"] == "theirs" for t in tickets):
        rest.append("One ticket needs the carrier. No setting here repairs it.")
    out = {"state": state, "headline": headline, "stops": stops, "rest": rest, "tickets": tickets, "risks": found,
           "peak_calls": settings.peak_calls,
           "changes": [{"id": k, "name": NAMES[k], "before": old[k], "after": new[k]} for k in changed],
           "settings": settings.model_dump()}
    out["text"] = change_text(out)
    return out


def _brief(v: dict) -> dict:
    return {k: v[k] for k in ("rule", "owner", "owner_name", "status", "title")}

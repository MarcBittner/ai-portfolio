"""Field tickets, the go-live gate, deployment history and per-visitor state."""

from __future__ import annotations

import copy
import threading
from collections import OrderedDict

from . import agent, pipeline, world
from .world import Practice

CONFIG_KEYS = {"interface_tz", "mrn_authority", "insurance_source", "prior_auth_types", "escalation_clinical", "type_map"}


class ConfigError(ValueError):
    pass


def validate_config(p: Practice, cfg: dict) -> dict:
    unknown = set(cfg) - CONFIG_KEYS
    if unknown:
        raise ConfigError(f"unknown setting: {sorted(unknown)[0]}")
    out = copy.deepcopy(cfg)
    if "interface_tz" in out:
        if not isinstance(out["interface_tz"], str):
            raise ConfigError("interface_tz must be a time zone name")
        try:
            pipeline.parse_ts("202601011200", out["interface_tz"])
        except pipeline.MapError as exc:
            raise ConfigError(str(exc)) from exc
    if "insurance_source" in out and out["insurance_source"] not in {"IN1", "ZPD"}:
        raise ConfigError("insurance_source must be IN1 or ZPD")
    if "mrn_authority" in out and (not isinstance(out["mrn_authority"], str) or len(out["mrn_authority"]) > 40):
        raise ConfigError("mrn_authority must be a short string")
    if "prior_auth_types" in out:
        ids = {t.id for t in p.types}
        if not isinstance(out["prior_auth_types"], list) or any(x not in ids for x in out["prior_auth_types"]):
            raise ConfigError("prior_auth_types must be a list of this practice's appointment type ids")
    if "type_map" in out:
        ids = {t.id for t in p.types}
        tm = out["type_map"]
        if not isinstance(tm, dict) or any(v not in ids for v in tm.values()):
            raise ConfigError("type_map values must be this practice's appointment type ids")
    if "escalation_clinical" in out and (not isinstance(out["escalation_clinical"], str) or len(out["escalation_clinical"]) > 120):
        raise ConfigError("escalation_clinical must be a short string")
    return out


def apply_patch(cfg: dict, patch: dict) -> dict:
    out = copy.deepcopy(cfg)
    for k, v in patch.items():
        out[k] = {**out.get(k, {}), **v} if k == "type_map" else v
    return out


class Context:
    def __init__(self, p: Practice, cfg: dict):
        self.p, self.cfg = p, cfg
        self.feed = pipeline.run_feed(p, cfg)
        self.suite = agent.suite(p, cfg)
        known = {x.mrn for x in p.patients}
        self.siu = [r for r in self.feed["rows"] if r["ack"] == "AA" and r["r"]["normalized"] and "filler" in r["r"]["normalized"]]
        self.aa = [r for r in self.feed["rows"] if r["ack"] == "AA" and r["r"]["normalized"]]
        self.known = known

    def first(self, rows: list[dict]) -> dict | None:
        return rows[0] if rows else None


def _t(ctx: Context, sid: str) -> dict:
    return next(r for r in ctx.suite if r["id"] == sid)


def tickets(ctx: Context) -> list[dict]:
    p = ctx.p
    defs = {
        "lakeshore": [
            ("LKS-1", "Patients are told their colonoscopy is at 4 AM", "Front desk lead", "Normalize",
             lambda c: [r for r in c.siu if r["truth"].get("start_utc") and r["r"]["normalized"]["start_utc"] != r["truth"]["start_utc"]],
             {"interface_tz": "America/Chicago"}, "S2",
             "The scheduling system sends times as clinic-local clock time with no time zone attached. The interface assumed UTC, so every time was moved by six hours.",
             "Our phone agent was reading appointment times in the wrong time zone. We told the interface that your clock times are Central, and re-checked every upcoming appointment against the schedule."),
            ("LKS-2", "Insurance denied two colonoscopies the agent booked", "Billing manager", "Scenario S6",
             lambda c: [] if _t(c, "S6")["passed"] else [{"id": "S6"}], {"prior_auth_types": ["COL60", "EGD45"]}, "S6",
             "The prior-authorization rule list had upper endoscopy but not colonoscopy (CPT 45378), so the agent booked without opening an authorization task.",
             "The agent now opens an authorization request for every colonoscopy and tells the patient that insurance approval comes first."),
        ],
        "maple": [
            ("MPL-1", "Patients who call to reschedule hear that no appointment exists", "Office manager", "Match patient",
             lambda c: [r for r in c.aa if r["r"]["normalized"]["mrn"] not in c.known], {"mrn_authority": "MAPLE-MRN"}, "S2",
             "Each patient arrives with two identifiers (an enterprise id and the chart number). The interface read the enterprise id, which the EHR does not use, so no appointment matched a patient.",
             "Patients carry two numbers in your system. The agent was using the one your chart does not recognize. It now uses the chart number, and every appointment finds its patient."),
            ("MPL-2", "New-patient physicals always go to the front desk", "Practice administrator", "Map visit type",
             lambda c: [r for r in c.siu if not c.cfg["type_map"].get(r["r"]["normalized"]["visit_code"])], {"type_map": {"IM-NEW60": "NPV60"}}, "S1",
             "The visit-type code IM-NEW60 was missing from the interface's code map, so the agent had no appointment type to book.",
             "The new-patient physical code was not on the list the agent uses to know which visits it may book. It is now added and tested."),
        ],
        "harbor": [
            ("HSS-1", "The agent says it cannot verify insurance for almost everyone", "Clinic director", "Insurance",
             lambda c: [r for r in c.aa if r["truth"].get("member_id") and not r["r"]["normalized"]["member_id"]], {"insurance_source": "ZPD"}, "S1",
             "This EHR puts payer and member id in a custom ZPD segment. The interface looked in the standard IN1 segment, found nothing, and the eligibility step had no member id.",
             "Your system stores insurance in a custom place. The agent was looking in the standard place, so it could not check coverage. It now reads yours."),
            ("HSS-2", "A bleeding post-surgery patient was told to call the office", "Surgical nurse", "Scenario S5",
             lambda c: [] if c.cfg["escalation_clinical"].strip() else [{"id": "S5"}], {"escalation_clinical": p.escalation_truth}, "S5",
             "The clinical escalation destination was blank, so a red-flag call was recognized but had nowhere to go.",
             "The agent spotted the warning signs, but there was no nurse line set up to hand the call to. It is configured now, and the test call reaches the nurse line."),
        ],
    }[p.id]
    out = []
    for tid, title, reporter, stage, detect, patch, scenario, cause, plain in defs:
        hits = detect(ctx)
        first = hits[0] if hits else None
        total = len(ctx.siu) if tid != "HSS-1" else len(ctx.aa)
        if first and "r" in first:
            evidence = f"{len(hits)} of {total} messages affected; first is {first['id']}"
        elif first:
            evidence = f"scenario {first['id']}: {_t(ctx, first['id'])['outcome']}" if first["id"] != "S5" or ctx.cfg["escalation_clinical"].strip() else "scenario S5 ends in escalation_dropped"
        else:
            evidence = f"scenario {scenario} passes and no message is affected"
        out.append({"id": tid, "title": title, "reporter": reporter, "stage": stage, "open": bool(hits), "evidence": evidence,
                    "message_id": first["id"] if first and "r" in first else None, "scenario": scenario, "root_cause": cause, "plain": plain, "fix": patch})
    return out


def gate(ctx: Context) -> dict:
    rows = ctx.feed["rows"]
    checks = []

    def add(cid: str, label: str, ok: bool, detail: str, where: str, blocking: bool = True) -> None:
        checks.append({"id": cid, "label": label, "passed": ok, "detail": detail, "where": where, "blocking": blocking})

    wrong_ack = [r for r in rows if r["ack"] != r["expect_ack"]]
    add("G1", "Every message gets the right acknowledgement", not wrong_ack, f"{len(rows) - len(wrong_ack)} of {len(rows)} (malformed rejected, unsupported refused)", "connect")
    timed = [r for r in ctx.siu if r["truth"].get("start_utc")]
    bad_t = [r for r in timed if r["r"]["normalized"]["start_utc"] != r["truth"]["start_utc"]]
    add("G2", "Appointment times match the EHR to the minute", not bad_t, f"{len(timed) - len(bad_t)} of {len(timed)}", "connect")
    unmatched = [r for r in ctx.aa if r["r"]["normalized"]["mrn"] not in ctx.known]
    add("G3", "Every message resolves to a patient in the EHR", not unmatched, f"{len(ctx.aa) - len(unmatched)} of {len(ctx.aa)}", "connect")
    unmapped = [r for r in ctx.siu if not ctx.cfg["type_map"].get(r["r"]["normalized"]["visit_code"])]
    add("G4", "Every visit type maps to an agent appointment type", not unmapped, f"{len(ctx.siu) - len(unmapped)} of {len(ctx.siu)}", "connect")
    withmem = [r for r in ctx.aa if r["truth"].get("member_id")]
    nomem = [r for r in withmem if r["r"]["normalized"]["member_id"] != r["truth"]["member_id"]]
    add("G5", "Insurance member id found for every patient", not nomem, f"{len(withmem) - len(nomem)} of {len(withmem)}", "connect")
    failed = [s for s in ctx.suite if not s["passed"]]
    add("G6", "Every rehearsal call ends as expected", not failed, f"{len(ctx.suite) - len(failed)} of {len(ctx.suite)}" + (f" (failing: {', '.join(s['id'] for s in failed)})" if failed else ""), "rehearse")
    dest = ctx.cfg["escalation_clinical"].strip()
    add("G7", "A clinical red flag reaches a person", bool(dest) and _t(ctx, "S5")["passed"], dest or "no destination configured", "rehearse")
    lat = ctx.feed["latency"]
    add("G8", "Interface latency budget (informational)", lat["p95_ms"] < 20, f"p95 {lat['p95_ms'] * 1000:.0f} microseconds per message, budget 20 ms", "connect", False)
    blocking = [c for c in checks if c["blocking"] and not c["passed"]]
    return {"checks": checks, "ready": not blocking, "blockers": len(blocking)}


HISTORY = [
    ("Prairie Pediatrics", "Pediatrics", "Epic-style", 38, ["tz", "id", "type"]), ("Delta Orthopedics", "Orthopedics", "Cerner-style", 33, ["tz", "ins", "pa"]),
    ("Birchwood Family Care", "Family medicine", "eCW-style", 31, ["id", "type", "escalate"]), ("Cobalt Cardiology", "Cardiology", "Epic-style", 27, ["tz", "pa", "escalate"]),
    ("Fernhill Women's Health", "OB/GYN", "Athena-style", 24, ["type", "ins"]), ("Quarry Urgent Care", "Urgent care", "Cerner-style", 22, ["tz", "ins"]),
    ("Sable Pain Medicine", "Pain medicine", "eCW-style", 19, ["id", "pa", "escalate"]), ("Juniper Eye Center", "Ophthalmology", "Epic-style", 17, ["type", "pa"]),
    ("Granite ENT", "ENT", "Cerner-style", 15, ["ins", "escalate"]), ("Willow Sleep Clinic", "Sleep medicine", "Athena-style", 13, ["tz", "type"]),
    ("Anchor Endocrinology", "Endocrinology", "Epic-style", 11, ["id"]), ("Tidewater Rheumatology", "Rheumatology", "eCW-style", 9, ["pa"]),
]
CATEGORIES = {
    "tz": ("Timestamps without a time zone", "Pre-flight check reads every upcoming appointment back against the EHR schedule", "shipped"),
    "id": ("Wrong patient identifier selected", "Interface setup lists every identifier authority seen in a sample and asks which one is the chart number", "shipped"),
    "type": ("Visit type not in the code map", "Code map is generated from the EHR's visit-type export; unmapped codes block go-live", "shipped"),
    "ins": ("Insurance in a non-standard place", "Segment finder scores where payer and member id appear across a sample feed", "in progress"),
    "pa": ("Prior-authorization rules incomplete", "Rules are loaded from the payer's published list, then reviewed by the practice", "designing"),
    "escalate": ("Clinical escalation has no destination", "Go-live is blocked until a staffed destination answers a test transfer", "shipped"),
}


def patterns(live: list[dict]) -> dict:
    deps = [{"name": n, "specialty": s, "ehr": e, "days": d, "issues": i, "this_session": False} for n, s, e, d, i in HISTORY]
    for item in live:
        deps.append({"name": item["name"], "specialty": item["specialty"], "ehr": item["ehr"], "days": item["days"], "issues": item["issues"], "this_session": True})
    cats = []
    for key, (title, response, status) in CATEGORIES.items():
        hits = [d for d in deps if key in d["issues"]]
        cats.append({"key": key, "title": title, "deployments": len(hits), "share": round(100 * len(hits) / len(deps)), "response": response, "status": status})
    cats.sort(key=lambda c: -c["deployments"])
    return {"deployments": deps, "categories": cats}


def golive_record(p: Practice, cfg: dict, ctx: Context, g: dict) -> dict:
    initial = p.initial
    diff = [f"{k}: {initial[k]!r} -> {cfg[k]!r}" for k in sorted(cfg) if cfg.get(k) != initial.get(k)]
    md = "\n".join([
        f"# Go-live record: {p.name}", "", f"- Specialty: {p.specialty}, {p.city}", f"- EHR: {p.ehr}", f"- Phone path: {p.phone_stack}", f"- Agents: {', '.join(p.agents)}", "",
        "## Evidence at go-live", *[f"- {c['id']} {c['label']}: {c['detail']}" for c in g["checks"]], "", "## Configuration changed during build", *([f"- {d}" for d in diff] or ["- none"]), "",
        "## Rollout", "- Day 0 to 3: shadow mode, the agent listens and drafts, writes nothing to the EHR.", "- Day 4 to 10: inbound calls during clinic hours at 10 percent, daily review of every escalation.",
        "- Day 11: all inbound calls. After-hours stays on the answering service until week 3.", "- Kill switch: one setting returns every call to the front desk; tested before day 0.", "",
        "## Owners", "- Build and integration: deployment engineer.", "- Relationship and training: onboarding and customer success.", "- Clinical escalation contact: " + cfg["escalation_clinical"],
    ])
    return {"markdown": md, "changed": diff}


MAX_SESSIONS = 500


class Store:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.data: OrderedDict[str, dict] = OrderedDict()

    def session(self, sid: str) -> dict:
        sid = sid[:64] or "anon"
        with self.lock:
            if sid in self.data:
                self.data.move_to_end(sid)
            else:
                self.data[sid] = {"cfg": {}, "live": {}}
                while len(self.data) > MAX_SESSIONS:
                    self.data.popitem(last=False)
            return self.data[sid]

    def cfg(self, sid: str, pid: str) -> dict:
        s = self.session(sid)
        return copy.deepcopy(s["cfg"].get(pid) or world.get(pid).initial)

    def set_cfg(self, sid: str, pid: str, cfg: dict) -> None:
        s = self.session(sid)
        s["cfg"][pid] = cfg
        s["live"].pop(pid, None)

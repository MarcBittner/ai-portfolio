"""The interface pipeline: raw HL7 in, ACK and FHIR out, one traced stage at a time."""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import hl7
from .world import Practice

UTC = ZoneInfo("UTC")
TS_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})(\d{2})?(\d{2})?(\d{2})?(?:([+-])(\d{2})(\d{2}))?$")
STATUS_BY_EVENT = {"S12": "booked", "S14": "booked", "S15": "cancelled", "S26": "noshow"}


class MapError(ValueError):
    pass


def parse_ts(value: str, tz_name: str) -> datetime:
    m = TS_RE.match(value.strip())
    if not m:
        raise MapError(f"timestamp {value!r} is not YYYYMMDD[HHMM[SS]][+/-ZZZZ]")
    y, mo, d, h, mi, s, sign, oh, om = m.groups()
    try:
        naive = datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), int(s or 0))
    except ValueError as exc:
        raise MapError(f"timestamp {value!r} is not a real date and time") from exc
    if sign:
        off = timedelta(hours=int(oh), minutes=int(om))
        return (naive - (off if sign == "+" else -off)).replace(tzinfo=UTC)
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise MapError(f"unknown interface time zone {tz_name!r}") from exc
    return naive.replace(tzinfo=tz).astimezone(UTC)


def iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def identifiers(seg: hl7.Segment) -> list[dict]:
    out = []
    for i in range(len(seg.reps(3))):
        out.append({"id": seg.get(3, comp=1, rep=i), "authority": seg.get(3, comp=4, rep=i), "type": seg.get(3, comp=5, rep=i)})
    return out


def normalize(msg: hl7.Message, cfg: dict) -> dict:
    pid = msg.seg("PID")
    ids = identifiers(pid)
    chosen = next((i for i in ids if i["authority"] == cfg["mrn_authority"]), None)
    out: dict = {
        "identifiers": ids, "mrn": chosen["id"] if chosen else None,
        "family": pid.get(5, comp=1), "given": pid.get(5, comp=2), "dob": pid.get(7), "phone": pid.get(13),
    }
    src = cfg["insurance_source"]
    if src == "IN1" and msg.seg("IN1"):
        out["payer"], out["member_id"] = msg.seg("IN1").get(4), msg.seg("IN1").get(36)
    elif src == "ZPD" and msg.seg("ZPD"):
        out["payer"], out["member_id"] = msg.seg("ZPD").get(2), msg.seg("ZPD").get(3)
    else:
        out["payer"], out["member_id"] = "", ""
    nte = msg.seg("NTE")
    out["note"] = nte.get(3) if nte else ""
    if msg.type == "SIU":
        sch = msg.seg("SCH")
        start, end = sch.get(11, comp=4), sch.get(11, comp=5)
        start_utc = parse_ts(start, cfg["interface_tz"])
        minutes = int(sch.get(11, comp=3) or 0) if sch.get(11, comp=3).isdigit() or not sch.get(11, comp=3) else -1
        if minutes < 0:
            raise MapError(f"duration {sch.get(11, comp=3)!r} in SCH-11.3 is not a number of minutes")
        out.update({
            "filler": sch.get(2), "status": STATUS_BY_EVENT[msg.event], "raw_start": start, "start_utc": iso(start_utc), "minutes": minutes,
            "end_utc": iso(parse_ts(end, cfg["interface_tz"])) if end else iso(start_utc + timedelta(minutes=minutes)),
            "visit_code": (msg.seg("AIS").get(3, comp=1) if msg.seg("AIS") else "") or sch.get(7, comp=1),
            "provider": msg.seg("AIP").get(3, comp=1) if msg.seg("AIP") else "",
        })
    return out


def appointment_resource(n: dict, cfg: dict, p: Practice) -> dict:
    atype = cfg["type_map"].get(n["visit_code"])
    res = {
        "resourceType": "Appointment", "status": n["status"], "identifier": [{"system": f"urn:{p.prefix.lower()}:filler", "value": n["filler"]}],
        "start": n["start_utc"], "end": n["end_utc"], "minutesDuration": n["minutes"],
        "participant": [{"actor": {"reference": f"Practitioner/{n['provider']}"}, "status": "accepted"}],
    }
    if n["mrn"]:
        res["participant"].insert(0, {"actor": {"reference": f"Patient/{n['mrn']}"}, "status": "accepted"})
    if atype:
        res["serviceType"] = [{"coding": [{"system": f"urn:{p.prefix.lower()}:visit-type", "code": atype, "display": p.type(atype).name}]}]
    return res


def validate_appointment(res: dict, p: Practice) -> dict:
    issues = []

    def bad(sev: str, code: str, diag: str, expr: str) -> None:
        issues.append({"severity": sev, "code": code, "diagnostics": diag, "expression": [expr]})

    refs = [x["actor"]["reference"] for x in res.get("participant", [])]
    pats = [r for r in refs if r.startswith("Patient/")]
    if not pats:
        bad("error", "required", "Appointment needs a Patient participant; none could be resolved from the message", "Appointment.participant")
    known = {x.mrn for x in p.patients}
    for r in pats:
        if r.split("/", 1)[1] not in known:
            bad("error", "not-found", f"{r} does not exist in the EHR patient index", "Appointment.participant.actor")
    if not any(r.startswith("Practitioner/") and r.split("/", 1)[1] in {x.id for x in p.providers} for r in refs):
        bad("error", "not-found", "no known Practitioner on the appointment", "Appointment.participant.actor")
    if not res.get("serviceType"):
        bad("error", "required", "serviceType is empty: the visit-type code has no entry in the interface's code map", "Appointment.serviceType")
    if res["status"] not in {"booked", "cancelled", "noshow", "arrived", "proposed"}:
        bad("error", "value", f"status {res['status']!r} is not in the Appointment status value set", "Appointment.status")
    if res["end"] <= res["start"]:
        bad("error", "invalid", "end is not after start", "Appointment.end")
    return {"resourceType": "OperationOutcome", "issue": issues or [{"severity": "information", "code": "informational", "diagnostics": "all checks passed"}]}


def patient_resource(n: dict, p: Practice) -> dict:
    return {"resourceType": "Patient", "identifier": [{"system": f"urn:{p.prefix.lower()}:mrn", "value": n["mrn"]}] if n["mrn"] else [],
            "name": [{"family": n["family"], "given": [n["given"]]}], "birthDate": f"{n['dob'][:4]}-{n['dob'][4:6]}-{n['dob'][6:8]}", "telecom": [{"system": "phone", "value": n["phone"]}]}


def validate_patient(res: dict) -> dict:
    issues = []
    if not res["identifier"]:
        issues.append({"severity": "error", "code": "required", "diagnostics": "no identifier carries the configured MRN authority", "expression": ["Patient.identifier"]})
    return {"resourceType": "OperationOutcome", "issue": issues or [{"severity": "information", "code": "informational", "diagnostics": "all checks passed"}]}


def process(p: Practice, cfg: dict, raw: str, truth: dict | None = None) -> dict:
    """Run one message through every stage. Returns the trace; never raises."""
    stages: list[dict] = []
    result: dict = {"ack_code": "AR", "ack": "", "normalized": None, "resource": None, "outcome": None, "stages": stages}

    def stage(name: str, status: str, summary: str, detail: dict | None, t0: int) -> None:
        stages.append({"name": name, "status": status, "summary": summary, "detail": detail or {}, "ms": round((time.perf_counter_ns() - t0) / 1e6, 3)})

    t0 = time.perf_counter_ns()
    stage("Receive", "ok", f"{len(raw)} bytes, {len(hl7.normalize_newlines(raw).split(chr(13)))} segments", {"first_line": hl7.normalize_newlines(raw).split("\r")[0]}, t0)
    t0 = time.perf_counter_ns()
    try:
        msg = hl7.parse(raw)
    except hl7.HL7Error as exc:
        stage("Parse", "fail", str(exc), {"segment": exc.segment}, t0)
        result["ack_code"] = "AR"
        result["ack"] = hl7.build_ack(None, "AR", [{"segment": exc.segment or "MSH", "field": exc.field_no, "code": exc.code, "message": str(exc)}]).replace("\r", "\n")
        return result
    stage("Parse", "ok", f"{msg.type}^{msg.event}, control id {msg.control_id or '(empty)'}", {"segments": [s.name for s in msg.segments]}, t0)
    t0 = time.perf_counter_ns()
    code, errors = hl7.validate_structure(msg)
    result["ack_code"] = code
    result["ack"] = hl7.build_ack(msg, code, errors).replace("\r", "\n")
    result["errors"] = errors
    stage("Validate and ACK", "ok" if code == "AA" else "fail", f"ACK {code}" + ("" if code == "AA" else f": {errors[0]['message']}"), {"errors": errors}, t0)
    if code != "AA":
        return result
    t0 = time.perf_counter_ns()
    try:
        n = normalize(msg, cfg)
    except (MapError, OverflowError, ValueError) as exc:
        stage("Normalize", "fail", str(exc), {}, t0)
        result["map_error"] = str(exc)
        return result
    result["normalized"] = n
    if msg.type == "SIU":
        zone = ZoneInfo(p.tz)
        local = datetime.fromisoformat(n["start_utc"].replace("Z", "+00:00")).astimezone(zone)
        diverged = bool(truth and truth.get("start_utc") and truth["start_utc"] != n["start_utc"])
        stage("Normalize", "fail" if diverged else "ok",
              f"raw {n['raw_start']!r} read as {cfg['interface_tz']} gives {n['start_utc']} ({local.strftime('%a %H:%M')} at the clinic)" if "+" not in n["raw_start"] and "-" not in n["raw_start"][8:]
              else f"raw {n['raw_start']!r} carries its own offset: {n['start_utc']} ({local.strftime('%a %H:%M')} at the clinic)",
              {"raw_start": n["raw_start"], "interface_tz": cfg["interface_tz"], "start_utc": n["start_utc"], **({"expected_utc": truth["start_utc"]} if diverged else {})}, t0)
    else:
        stage("Normalize", "ok", f"patient {n['given']} {n['family']}", {}, t0)
    t0 = time.perf_counter_ns()
    known = {x.mrn for x in p.patients}
    if n["mrn"]:
        stage("Match patient", "ok" if n["mrn"] in known else "fail", f"MRN {n['mrn']} " + ("found in the EHR patient index" if n["mrn"] in known else "not in the EHR patient index"),
              {"identifiers": n["identifiers"]}, t0)
    else:
        found = ", ".join(i["authority"] for i in n["identifiers"]) or "none"
        stage("Match patient", "fail", f"no PID-3 identifier has authority {cfg['mrn_authority']!r} (the message carries: {found})", {"identifiers": n["identifiers"]}, t0)
    if msg.type == "SIU":
        t0 = time.perf_counter_ns()
        mapped = cfg["type_map"].get(n["visit_code"])
        stage("Map visit type", "ok" if mapped else "fail", f"{n['visit_code']} maps to {mapped}" if mapped else f"{n['visit_code']} has no entry in the visit-type map", {"visit_code": n["visit_code"], "mapped": mapped}, t0)
        n["type"] = mapped
        t0 = time.perf_counter_ns()
        has = bool(n["member_id"])
        status = "ok" if has else ("fail" if truth and truth.get("member_id") else "warn")
        summary = f"{n['payer']} member {n['member_id']}" if has else f"no member id found in {cfg['insurance_source']}"
        stage("Insurance", status, summary, {"source": cfg["insurance_source"]}, t0)
        t0 = time.perf_counter_ns()
        res = appointment_resource(n, cfg, p)
    else:
        t0 = time.perf_counter_ns()
        res = patient_resource(n, p)
    result["resource"] = res
    outcome = validate_appointment(res, p) if res["resourceType"] == "Appointment" else validate_patient(res)
    result["outcome"] = outcome
    errs = [i for i in outcome["issue"] if i["severity"] == "error"]
    stage("FHIR write", "fail" if errs else "ok", f"{res['resourceType']} rejected: {errs[0]['diagnostics']}" if errs else f"{res['resourceType']} accepted", {"issues": len(errs)}, t0)
    return result


def run_feed(p: Practice, cfg: dict) -> dict:
    rows, lat = [], []
    for m in p.feed:
        t0 = time.perf_counter_ns()
        r = process(p, cfg, m["raw"], m["truth"])
        lat.append((time.perf_counter_ns() - t0) / 1e6)
        failing = [s["name"] for s in r["stages"] if s["status"] == "fail"]
        rows.append({"id": m["id"], "kind": m["kind"], "expect_ack": m["expect_ack"], "ack": r["ack_code"], "failing": failing, "r": r, "truth": m["truth"]})
    lat.sort()
    return {"rows": rows, "latency": {"n": len(lat), "p50_ms": round(lat[len(lat) // 2], 3), "p95_ms": round(lat[int(len(lat) * 0.95) - 1], 3), "max_ms": round(lat[-1], 3)}}


def calendar(p: Practice, cfg: dict) -> tuple[list[dict], dict]:
    """What the agent believes: the appointments and insurance the interface managed to build from the feed."""
    rows = run_feed(p, cfg)["rows"]
    cal: dict[str, dict] = {}
    ins: dict[str, dict] = {}
    for row in rows:
        n = row["r"]["normalized"]
        if not n or row["ack"] != "AA":
            continue
        if n["mrn"] and n["member_id"]:
            ins[n["mrn"]] = {"payer": n["payer"], "member_id": n["member_id"]}
        if "filler" not in n:
            continue
        cal[n["filler"]] = {"filler": n["filler"], "mrn": n["mrn"], "start_utc": n["start_utc"], "minutes": n["minutes"], "provider": n["provider"],
                            "type": cfg["type_map"].get(n["visit_code"]), "status": n["status"]}
    return [a for a in cal.values() if a["status"] == "booked"], ins

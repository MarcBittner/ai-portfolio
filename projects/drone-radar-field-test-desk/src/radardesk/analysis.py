import csv
import io
import math

from .radar import CONDITIONS, PD_REQUIRED, PFA, RADARS, Radar, pd, range_at_pd

Z90 = 1.645
MAX_ROWS = 500
FLOWN = "x"  # the only radar the sample flights were flown with

# Flight log of Radar A against a quadcopter of about 0.01 m2: condition, range bin centre (m), looks, hits.
SAMPLE_LOG = """condition,range_m,looks,hits
open,2000,60,59
open,3000,60,57
open,4000,60,55
open,5000,60,49
open,6000,60,41
open,7000,60,32
treeline,1500,40,40
treeline,2000,40,36
treeline,2500,40,30
treeline,3000,40,25
treeline,3500,40,20
treeline,4000,40,11
crossing,1000,30,2
crossing,1500,30,1
crossing,2000,30,0
"""


def required_range(threat_speed: float, warning_s: float, keep_out_m: float) -> float:
    return keep_out_m + threat_speed * warning_s


def requirements(needs: dict) -> list[dict]:
    need_m = required_range(needs["threat_speed"], needs["warning_s"], needs["keep_out_m"])
    return [
        {"id": "REQ-1", "said": "I need time to react before it is on top of us.",
         "text": f"The radar shall detect a {needs['rcs_m2']} m2 drone with probability {PD_REQUIRED} "
                 f"at {need_m:.0f} m or more, with a treeline behind the drone.",
         "why": f"{needs['keep_out_m']:.0f} m keep-out + {needs['threat_speed']:.0f} m/s x {needs['warning_s']:.0f} s"},
        {"id": "REQ-2", "said": "They do not always fly straight at us.",
         "text": f"The radar shall detect a drone whose speed toward or away from it is "
                 f"{needs['min_velocity']} m/s or more.", "why": "slow and near-crossing flight paths"},
        {"id": "REQ-3", "said": "The fast ones are the ones that worry me.",
         "text": f"The radar shall measure closing speeds up to {needs['threat_speed']:.0f} m/s without ambiguity.",
         "why": "same threat speed as REQ-1"},
        {"id": "REQ-4", "said": "Do not give me a picture that is already old.",
         "text": f"The radar shall revisit each track every {needs['revisit_s']} s or less.", "why": "track freshness"},
        {"id": "REQ-5", "said": "It has to run off the truck.",
         "text": f"The radar shall draw {needs['draw_w']:.0f} W or less.", "why": "vehicle power budget"},
    ]


def assess(radar: Radar, needs: dict) -> dict:
    need_m = required_range(needs["threat_speed"], needs["warning_s"], needs["keep_out_m"])
    reach = range_at_pd(radar, needs["rcs_m2"], CONDITIONS["treeline"]["planned_loss_db"])
    checks = [
        ("REQ-1", reach >= need_m, f"{reach:.0f} m predicted, {need_m:.0f} m needed"),
        ("REQ-2", radar.min_velocity <= needs["min_velocity"], f"{radar.min_velocity:.1f} m/s slowest seen"),
        ("REQ-3", radar.max_velocity >= needs["threat_speed"], f"{radar.max_velocity:.0f} m/s unambiguous"),
        ("REQ-4", radar.revisit_s <= needs["revisit_s"], f"{radar.revisit_s} s revisit"),
        ("REQ-5", radar.draw_w <= needs["draw_w"], f"{radar.draw_w:.0f} W"),
    ]
    return {
        "key": radar.key, "name": radar.name, "kind": radar.kind, "freq_ghz": radar.freq_ghz,
        "reach_m": round(reach), "margin_pct": round(100 * (reach / need_m - 1)),
        "checks": [{"id": i, "ok": ok, "detail": d} for i, ok, d in checks],
        "passed": sum(ok for _, ok, _ in checks),
    }


def trade_study(needs: dict) -> dict:
    rows = sorted((assess(r, needs) for r in RADARS.values()),
                  key=lambda a: (a["passed"], a["margin_pct"]), reverse=True)
    best = rows[0]
    if best["passed"] == len(best["checks"]):
        verdict = f"{best['name']} meets all five on paper, with {best['margin_pct']}% range margin."
    else:
        failed = ", ".join(c["id"] for c in best["checks"] if not c["ok"])
        verdict = f"No candidate meets all five. Closest is {best['name']}, which misses {failed}."
    return {"candidates": rows, "verdict": verdict}


def parse_log(text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text.strip()))
    if reader.fieldnames != ["condition", "range_m", "looks", "hits"]:
        raise ValueError("First line must be: condition,range_m,looks,hits")
    rows = []
    for n, raw in enumerate(reader, start=2):
        try:
            row = {"condition": raw["condition"].strip(), "range_m": float(raw["range_m"]),
                   "looks": int(raw["looks"]), "hits": int(raw["hits"])}
        except (ValueError, TypeError, AttributeError):
            raise ValueError(f"Line {n}: need a condition and three numbers") from None
        if row["condition"] not in CONDITIONS:
            raise ValueError(f"Line {n}: condition must be one of {', '.join(CONDITIONS)}")
        if not (100 <= row["range_m"] <= 50_000 and 0 <= row["hits"] <= row["looks"] <= 100_000 and row["looks"]):
            raise ValueError(f"Line {n}: range must be 100 to 50000 m and hits between 0 and looks")
        rows.append(row)
        if len(rows) > MAX_ROWS:
            raise ValueError(f"At most {MAX_ROWS} rows")
    if not rows:
        raise ValueError("The log has no rows")
    return rows


def wilson(hits: int, looks: int) -> tuple[float, float]:
    p, z2 = hits / looks, Z90**2
    mid = (p + z2 / (2 * looks)) / (1 + z2 / looks)
    half = Z90 * math.sqrt(p * (1 - p) / looks + z2 / (4 * looks**2)) / (1 + z2 / looks)
    return max(0.0, mid - half), min(1.0, mid + half)


def fit_loss_db(radar: Radar, rows: list[dict], rcs_m2: float) -> float:
    """Extra loss in dB that best explains the hits and misses (maximum likelihood, 0.1 dB grid)."""
    def likelihood(loss: float) -> float:
        total = 0.0
        for r in rows:
            p = min(max(pd(radar, r["range_m"], rcs_m2, loss), PFA), 1 - 1e-9)
            total += r["hits"] * math.log(p) + (r["looks"] - r["hits"]) * math.log(1 - p)
        return total
    return max((i / 10 for i in range(-100, 301)), key=likelihood)


def analyse(log: str, needs: dict) -> dict:
    radar = RADARS[FLOWN]
    rows = parse_log(log)
    need_m = required_range(needs["threat_speed"], needs["warning_s"], needs["keep_out_m"])
    conditions = []
    for key, cond in CONDITIONS.items():
        mine = sorted((r for r in rows if r["condition"] == key), key=lambda r: r["range_m"])
        if not mine:
            continue
        radial = needs["threat_speed"] * math.cos(math.radians(cond["angle_deg"]))
        blind = radial < radar.min_velocity
        points = []
        for r in mine:
            low, high = wilson(r["hits"], r["looks"])
            points.append({**r, "observed": r["hits"] / r["looks"], "low": low, "high": high,
                           "predicted": PFA if blind else pd(radar, r["range_m"], needs["rcs_m2"],
                                                            cond["planned_loss_db"])})
        out = {"key": key, "label": cond["label"], "points": points, "blind": blind,
               "radial_speed": round(radial, 1), "planned_loss_db": cond["planned_loss_db"],
               "measured_loss_db": None, "measured_reach_m": None}
        if not blind:
            out["measured_loss_db"] = fit_loss_db(radar, mine, needs["rcs_m2"])
            out["measured_reach_m"] = round(range_at_pd(radar, needs["rcs_m2"], out["measured_loss_db"]))
        conditions.append(out)
    verdicts = [verdict(c, need_m) for c in conditions]
    return {"radar": radar.name, "required_range_m": round(need_m), "conditions": conditions,
            "verdicts": verdicts, "findings": findings(radar, conditions, verdicts, needs, need_m)}


def verdict(cond: dict, need_m: float) -> dict:
    """Judged on the nearest tested range at or beyond the requirement, so a pass is never extrapolated."""
    beyond = [p for p in cond["points"] if p["range_m"] >= need_m]
    base = {"condition": cond["key"], "label": cond["label"]}
    if not beyond:
        worst = cond["points"][-1]
        if worst["high"] < PD_REQUIRED:
            return {**base, "result": "Failed", "evidence":
                    f"{worst['hits']} of {worst['looks']} at {worst['range_m']:.0f} m, closer than required"}
        return {**base, "result": "Not enough data",
                "evidence": f"nothing flown at {need_m:.0f} m or beyond"}
    p = beyond[0]
    result = "Verified" if p["low"] >= PD_REQUIRED else "Failed" if p["high"] < PD_REQUIRED else "Not enough data"
    return {**base, "result": result, "evidence":
            f"{p['hits']} of {p['looks']} at {p['range_m']:.0f} m "
            f"(90% interval {p['low']:.2f} to {p['high']:.2f}, need {PD_REQUIRED})"}


def findings(radar: Radar, conditions: list[dict], verdicts: list[dict], needs: dict, need_m: float) -> list[dict]:
    out = []
    for cond, v in zip(conditions, verdicts):
        if cond["blind"]:
            detail = (f"Speed toward the radar is {cond['radial_speed']} m/s and the radar needs "
                      f"{radar.min_velocity:.1f} m/s. Try a longer dwell or a second sensor for this path.")
            if cond["radial_speed"] < needs["min_velocity"]:
                detail += (f" REQ-2 only asks for {needs['min_velocity']} m/s, so the radar can pass it and still "
                           "miss this drone. Agree with the operator whether REQ-2 should be tighter.")
            out.append({"owner": "Signal processing", "title": f"{cond['label']}: drone is inside the clutter notch",
                        "detail": detail})
            continue
        gap = cond["measured_loss_db"] - cond["planned_loss_db"]
        if v["result"] == "Failed":
            out.append({"owner": "Systems", "title": f"{cond['label']}: misses the range requirement",
                        "detail": f"Detection range is about {cond['measured_reach_m']} m against "
                                  f"{need_m:.0f} m required."})
        if gap >= 3:
            out.append({"owner": "RF and antenna", "title": f"{cond['label']}: {gap:.1f} dB more loss than planned",
                        "detail": f"Plan assumed {cond['planned_loss_db']:.0f} dB, the flights fit "
                                  f"{cond['measured_loss_db']:.1f} dB. Check clutter filtering and antenna tilt."})
        if v["result"] == "Not enough data":
            out.append({"owner": "Test", "title": f"{cond['label']}: fly more passes",
                        "detail": f"The result cannot be called either way: {v['evidence']}."})
    return out


def customer_update(result: dict) -> str:
    lines = [f"Field test summary: {result['radar']}",
             (f"Requirement: detect the drone at {result['required_range_m']} m or more, "
              f"{int(PD_REQUIRED * 100)}% of the time."), ""]
    lines += [f"- {v['label']}: {v['result']}. {v['evidence']}." for v in result["verdicts"]]
    lines += ["", "Actions:"]
    lines += [f"- [{f['owner']}] {f['title']}" for f in result["findings"]] or ["- None."]
    return "\n".join(lines)


def sysml(needs: dict, result: dict) -> str:
    out = ["package CounterDroneRadar {"]
    for r in requirements(needs):
        out.append(f"    requirement def <'{r['id']}'> '{r['id']}' {{\n        doc /* {r['text']} */\n    }}")
    for v in result["verdicts"]:
        out.append(f"    // {v['condition']}: REQ-1 {v['result']} -- {v['evidence']}\n"
                   f"    verification def 'Flight_{v['condition']}' {{\n"
                   f"        objective {{ verify 'REQ-1'; }}\n    }}")
    out.append("}")
    return "\n".join(out)

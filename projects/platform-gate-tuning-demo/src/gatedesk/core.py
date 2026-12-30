"""Replay of gate results: what each block/warn/off setting would have stopped, delayed and proved."""
import csv
import io
import json
import random

BLOCK, WARN, OFF = "block", "warn", "off"
WAIT_MINUTES = 45

# id, name, minutes, chance of a real fault, chance of a false alarm, share of false alarms from one noisy rule,
# share of real faults that rule finds, controls the run is evidence for
_GATES = [
    ("secrets", "Secret scan", 0.5, 0.012, 0.010, 0.70, 0.05, ["SOC 2 CC6.1", "ISO 27001 A.5.17"]),
    ("deps", "Dependency scan", 2.0, 0.030, 0.140, 0.75, 0.10, ["SOC 2 CC7.1", "ISO 27001 A.8.8"]),
    ("iac", "Infrastructure policy", 1.5, 0.040, 0.060, 0.60, 0.15, ["SOC 2 CC8.1", "ISO 27001 A.8.9"]),
    ("image", "Image scan", 3.0, 0.020, 0.180, 0.80, 0.05, ["SOC 2 CC7.1", "ISO 27001 A.8.8"]),
    ("sign", "SBOM and signature", 1.0, 0.006, 0.004, 0.0, 0.0, ["SOC 2 CC8.1", "ISO 27001 A.5.21"]),
    ("tests", "Unit and contract tests", 6.0, 0.070, 0.050, 0.65, 0.05, ["SOC 2 CC8.1", "ISO 27001 A.8.29"]),
    ("agent", "Agent change review", 0.5, 0.025, 0.070, 0.60, 0.10, ["SOC 2 CC8.1", "ISO 27001 A.8.32"]),
]
GATES = [
    {"id": g[0], "name": g[1], "minutes": g[2], "controls": g[7]} for g in _GATES
]
IDS = [g["id"] for g in GATES]


def history(count: int = 600, seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    builds = []
    for n in range(1, count + 1):
        by_agent = rng.random() < 0.45
        flags = {}
        for gid, _, _, real, false, noisy, found, _ in _GATES:
            if gid == "agent" and not by_agent:
                continue
            boost = 1.6 if by_agent and gid in ("secrets", "iac") else 1.0
            roll = rng.random()
            if roll < real * boost:
                flags[gid] = {"real": True, "noisy": rng.random() < found}
            elif roll < real * boost + false:
                flags[gid] = {"real": False, "noisy": rng.random() < noisy}
        builds.append({"id": f"b{n:03d}", "agent": by_agent, "flags": flags})
    return builds


HISTORY = history()


def replay(modes: dict, quiet: list[str] | None = None, builds: list[dict] | None = None) -> dict:
    builds = HISTORY if builds is None else builds
    quiet = set(quiet or [])
    mode = {i: modes.get(i, BLOCK) for i in IDS}
    per = {i: {"caught": 0, "missed": 0, "false_alarms": 0, "false_blocks": 0} for i in IDS}
    blocked = false_blocked = shipped = 0
    examples = []
    for build in builds:
        seen = {g: f for g, f in build["flags"].items() if mode[g] != OFF and not (g in quiet and f["noisy"])}
        stoppers = [g for g in seen if mode[g] == BLOCK]
        real = [g for g, f in build["flags"].items() if f["real"]]
        if stoppers:
            blocked += 1
            if not real:
                false_blocked += 1
                for g in stoppers:
                    per[g]["false_blocks"] += 1
        for g, f in seen.items():
            if not f["real"]:
                per[g]["false_alarms"] += 1
        for g in real:
            per[g]["caught" if stoppers else "missed"] += 1
        if real and not stoppers:
            shipped += 1
            if len(examples) < 8:
                examples.append({"build": build["id"], "agent": build["agent"], "gates": real})
    controls: dict[str, dict] = {}
    for gate in GATES:
        for control in gate["controls"]:
            row = controls.setdefault(control, {"control": control, "gates": [], "modes": []})
            row["gates"].append(gate["name"])
            row["modes"].append(mode[gate["id"]])
    evidence = []
    for row in controls.values():
        found = row.pop("modes")
        row["status"] = ("enforced" if all(m == BLOCK for m in found)
                         else "no evidence" if all(m == OFF for m in found)
                         else "partial" if OFF in found else "recorded, not enforced")
        evidence.append(row)
    return {
        "builds": len(builds),
        "blocked": blocked,
        "false_blocked": false_blocked,
        "hours_waiting": round(false_blocked * WAIT_MINUTES / 60, 1),
        "faults_shipped": shipped,
        "gate_minutes": round(sum(g["minutes"] for g in GATES if mode[g["id"]] != OFF), 1),
        "gates": [{"id": g["id"], "name": g["name"], "mode": mode[g["id"]], **per[g["id"]]} for g in GATES],
        "evidence": sorted(evidence, key=lambda r: r["control"]),
        "shipped_examples": examples,
    }


def recommend(builds: list[dict] | None = None, floor: float = 0.3) -> dict:
    """Block where at least `floor` of a gate's alarms are real; warn elsewhere. Never turns a gate off.

    A noisy rule is silenced only where the gate has many more false alarms behind that rule than real faults.
    """
    builds = HISTORY if builds is None else builds
    modes, quiet, why = {}, [], []
    for gate in GATES:
        gid = gate["id"]
        flags = [b["flags"][gid] for b in builds if gid in b["flags"]]
        noisy = [f for f in flags if f["noisy"]]
        if noisy and sum(f["real"] for f in noisy) * 10 <= len(noisy):
            quiet.append(gid)
            flags = [f for f in flags if not f["noisy"]]
        share = sum(f["real"] for f in flags) / len(flags) if flags else 1.0
        modes[gid] = BLOCK if share >= floor or gid in ("secrets", "sign") else WARN
        dear = gid in ("secrets", "sign")
        note = " after silencing its noisy rule" if gid in quiet else ""
        kept = "; always blocks, the harm of one miss is too high" if dear and share < floor else ""
        why.append(f"{gate['name']}: {round(share * 100)}% of alarms are real{note}, so it {modes[gid]}s{kept}.")
    return {"modes": modes, "quiet": quiet, "why": why}


def policy(modes: dict, quiet: list[str], builds: list[dict] | None = None) -> str:
    result = replay(modes, quiet, builds)
    return json.dumps({
        "gates": [{"gate": g["id"], "on_finding": g["mode"], "noisy_rule_silenced": g["id"] in quiet}
                  for g in result["gates"]],
        "replayed_builds": result["builds"],
        "false_blocks": result["false_blocked"],
        "faults_shipped": result["faults_shipped"],
        "controls": {r["control"]: r["status"] for r in result["evidence"]},
    }, indent=2)


def parse_csv(text: str) -> list[dict]:
    """Lines of build,gate,verdict where verdict is real, false or pass."""
    builds: dict[str, dict] = {}
    for n, row in enumerate(csv.reader(io.StringIO(text.strip())), 1):
        cells = [c.strip() for c in row]
        if not any(cells) or (n == 1 and cells[0].lower() == "build"):
            continue
        if len(cells) != 3:
            raise ValueError(f"line {n}: expected build,gate,verdict")
        build, gate, verdict = cells[0], cells[1].lower(), cells[2].lower()
        if gate not in IDS:
            raise ValueError(f"line {n}: gate must be one of {', '.join(IDS)}")
        if verdict not in ("real", "false", "pass"):
            raise ValueError(f"line {n}: verdict must be real, false or pass")
        entry = builds.setdefault(build, {"id": build[:40], "agent": False, "flags": {}})
        if verdict != "pass":
            entry["flags"][gate] = {"real": verdict == "real", "noisy": False}
    if not builds:
        raise ValueError("no rows: paste lines of build,gate,verdict")
    return list(builds.values())

"""A made-up vehicle with one hidden fault. The visitor's actions are replayed from the start on every call, so the server keeps nothing."""
from __future__ import annotations

CASES = {
    "reboot": {
        "title": "Computer restarts when the camera streams",
        "report": "“It flies fine on the bench. As soon as we start the video feed the mission computer drops out and comes back a minute later.”",
    },
    "video": {
        "title": "No picture after a cable repair",
        "report": "“We made a new payload cable last night in the tent. The camera lights up, but there is no video.”",
    },
    "radio": {
        "title": "Ground station hears nothing",
        "report": "“Since this morning the ground station shows no heartbeat from the vehicle. The radio light is on.”",
    },
}

POINTS = {
    "bat": ("Battery, main connector", "volts"),
    "reg": ("5 V regulator output", "volts"),
    "cc": ("J3 pin 1, computer power input", "volts"),
    "pay": ("J4 pin 1, camera 12 V", "volts"),
    "j3": ("J3 power lead, end to end", "ohms"),
    "j4": ("J4 camera data pins, end to end", "ohms"),
    "j5": ("J5 radio TX/RX wires, end to end", "ohms"),
}

COMMANDS = {
    "dmesg": "dmesg | tail -n 4",
    "journal": "journalctl -u mission --since today",
    "link": "ip -br link show eth1",
    "ping": "ping -c 3 10.0.4.20",
    "config": "cat /etc/mission/telemetry.conf",
    "serial": "timeout 2 cat /dev/ttyTHS1 | xxd | head -n 3",
}

# id: (label, needs power off)
REPAIRS = {
    "j3": ("Replace the J3 power lead", True),
    "j4": ("Re-crimp the J4 cable to the pinout", True),
    "battery": ("Swap the flight battery", True),
    "radio": ("Swap the telemetry radio", True),
    "baud": ("Set telemetry baud to 57600 and restart the service", False),
    "reflash": ("Reflash the computer image", False),
}
FIXES = {"reboot": "j3", "video": "j4", "radio": "baud"}
# Observations that show the cause itself, not only the symptom.
PROOF = {"reboot": {"measure:cc:load", "measure:j3"}, "video": {"measure:j4"}, "radio": {"run:config", "run:serial"}}


def _volts(point: str, broken: bool, case: str, load: bool) -> tuple[str, str]:
    sag = broken and case == "reboot"
    value = {
        "bat": 23.6 if load else 24.1,
        "reg": 5.08,
        "cc": (4.41 if sag else 5.02) if load else 5.06,
        "pay": 11.9,
    }[point]
    good = {"bat": value >= 22.0, "reg": 4.9 <= value <= 5.2, "cc": value >= 4.75, "pay": 11.4 <= value <= 12.6}[point]
    return f"{value:.2f} V", "in range" if good else "below the 4.75 V the computer needs"


def _ohms(point: str, broken: bool, case: str) -> tuple[str, str]:
    if point == "j3":
        if broken and case == "reboot":
            return "0.92 Ω (green crust on pin 1)", "should be under 0.20 Ω"
        return "0.08 Ω", "in range"
    if point == "j4":
        if broken and case == "video":
            return "pin 3 → 4, pin 4 → 3 (crossed)", "pinout says 3 → 3, 4 → 4"
        return "1→1, 2→2, 3→3, 4→4, all under 0.3 Ω", "matches the pinout"
    return "0.2 Ω each way, TX to RX crossed as drawn", "matches the pinout"


def _command(cmd: str, broken: bool, case: str) -> str:
    bad = case if broken else ""
    if cmd == "dmesg":
        if bad == "reboot":
            return "[ 41.2] soctherm: under-voltage detected on VDD_IN\n[ 41.3] soctherm: throttling\n-- log ends: power lost --"
        if bad == "video":
            return "[ 12.0] eth1: link is down"
        return "[ 12.0] eth1: link up 100Mbps\n[ 12.4] no warnings since boot"
    if cmd == "journal":
        if bad == "reboot":
            return "09:14:02 stream: started\n09:14:09 -- Boot 2 --\n09:15:31 stream: started\n09:15:36 -- Boot 3 --"
        if bad == "radio":
            return "07:02 update: release 4.2 installed, config replaced\n07:03 telemetry: opened /dev/ttyTHS1\n07:03 telemetry: 0 valid frames"
        if bad == "video":
            return "09:40 stream: camera 10.0.4.20 unreachable, retrying"
        return "09:40 stream: running\n09:40 telemetry: heartbeats 1 Hz"
    if cmd == "link":
        return "eth1  DOWN  <NO-CARRIER,BROADCAST,UP>" if bad == "video" else "eth1  UP    <BROADCAST,UP,LOWER_UP>"
    if cmd == "ping":
        lost = 100 if bad == "video" else 0
        return f"3 packets transmitted, {3 - 3 * lost // 100} received, {lost}% packet loss"
    if cmd == "config":
        baud = 115200 if bad == "radio" else 57600
        return f"port = /dev/ttyTHS1\nbaud = {baud}\n# radio data sheet: fixed at 57600"
    if bad == "radio":
        return "00000000: e600 80fe 0618 e000 f89e 7800 0680 fe18  (noise: no frame start byte)"
    return "00000000: fd09 0000 2a01 0100 0000 0000 0000 0203  (frames start with fd)"


def _preflight(case: str, broken: bool) -> list[dict]:
    rows = [("Computer stays up while the camera streams", "reboot"), ("Camera picture reaches the computer", "video"), ("Ground station receives heartbeats", "radio")]
    return [{"check": name, "ok": not (broken and case == kind)} for name, kind in rows]


def _handover(case: str, evidence: list[str]) -> dict:
    operator, change = {
        "reboot": (
            "The power lead to the computer was corroded. It is replaced. Before each flight: look into J3 for green or white crust, and cap it when stored wet.",
            "Specify a sealed, gold-plated J3 and log input voltage, so a sag shows in telemetry before the computer drops.",
        ),
        "video": (
            "The new cable had two wires swapped. It is re-crimped to the pinout. After any cable repair: run preflight and see the picture before leaving the tent.",
            "Key and colour-mark the J4 cable and put its pinout card in the repair kit.",
        ),
        "radio": (
            "The morning update changed a radio setting. It is put back. After any update: wait for the ground station heartbeat before you walk out.",
            "Release 4.2 overwrites telemetry.conf. Keep the site's baud across updates and fail preflight when no valid frame arrives.",
        ),
    }[case]
    return {"operator": operator, "engineering": change, "evidence": evidence}


def replay(case: str, actions: list[dict]) -> dict:
    if case not in CASES:
        raise ValueError("unknown case")
    if len(actions) > 60:
        raise ValueError("at most 60 actions: restart the case")
    power, broken, proven, passed, closed = True, True, False, False, None
    log: list[dict] = []
    evidence: list[str] = []

    def add(title: str, text: str, kind: str = "ok") -> None:
        log.append({"title": title, "text": text, "kind": kind})

    for a in actions:
        kind, ident = a.get("type"), a.get("id")
        if closed:
            add("Job is closed", "Restart the case to try another path.", "refused")
        elif kind == "power":
            power = not power
            add("Battery connected" if power else "Battery disconnected", "Volts can be read." if power else "Safe to meter continuity and to repair.")
        elif kind == "measure" and ident in POINTS:
            name, unit = POINTS[ident]
            load = bool(a.get("load")) and unit == "volts"
            if unit == "volts" and not power:
                add(name, "0.00 V: the battery is disconnected.", "refused")
                continue
            if unit == "ohms" and power:
                add(name, "Not measured. Continuity on a powered lead can damage the meter and the board: disconnect the battery first.", "refused")
                continue
            value, note = _volts(ident, broken, case, load) if unit == "volts" else _ohms(ident, broken, case)
            text = f"{value}: {note}"
            name += ", camera streaming" if load else ""
            add(name, text)
            key = f"measure:{ident}:load" if load else f"measure:{ident}"
            if broken and key in PROOF[case]:
                proven = True
            evidence.append(f"{name}: {text}")
        elif kind == "run" and ident in COMMANDS:
            if not power:
                add("$ " + COMMANDS[ident], "No answer: the computer has no power.", "refused")
                continue
            text = _command(ident, broken, case)
            add("$ " + COMMANDS[ident], text, "term")
            if broken and f"run:{ident}" in PROOF[case]:
                proven = True
            evidence.append(f"$ {COMMANDS[ident]} → {text.splitlines()[0]}")
        elif kind == "repair" and ident in REPAIRS:
            label, needs_off = REPAIRS[ident]
            if needs_off and power:
                add(label, "Stopped: disconnect the battery before you touch wiring or parts.", "refused")
            elif not needs_off and not power:
                add(label, "No power: connect the battery first.", "refused")
            else:
                passed = False
                if ident == FIXES[case]:
                    broken = False
                add(label, "Done. Not proven until preflight passes.")
        elif kind == "preflight":
            if not power:
                add("Preflight", "No power: connect the battery first.", "refused")
                continue
            rows = _preflight(case, broken)
            passed = all(r["ok"] for r in rows)
            add("Preflight " + ("passed" if passed else "failed"), "\n".join(("PASS  " if r["ok"] else "FAIL  ") + r["check"] for r in rows), "ok" if passed else "fail")
        elif kind == "close":
            if not passed:
                add("Not handed back", "No passing preflight since the last repair.", "refused")
            elif not proven:
                add("Not handed back", "It works, but nothing you read shows why it failed. Restart the case and catch the cause, or it will come back in the field.", "refused")
            else:
                closed = _handover(case, evidence)
                add("Handed back", "Cause shown, repair made, preflight passed.")
        else:
            raise ValueError("unknown action")
    return {"power": power, "log": log, "handover": closed}

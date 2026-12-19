from __future__ import annotations

import asyncio
import hashlib
import os
from datetime import timedelta

import httpx
import numpy as np

from shopline import config, contract, db, ingest
from shopline.seed import PROCESS, STATIONS

SCENARIOS = {
    "drop": {"device": "W-03", "title": "Uplink drops on W-03",
             "what": "W-03 loses its network for 30 line-seconds, buffers on the device and flushes the batches late and out of order."},
    "dup": {"device": "W-04", "title": "Gateway retries on W-04",
            "what": "The W-04 gateway times out and sends every batch twice."},
    "fw2": {"device": "W-06", "title": "Firmware update on W-06",
            "what": "W-06 is flashed with schema v2: it now sends gas_cfh (cubic feet per hour) instead of gas_lpm."},
    "drift": {"device": "W-07", "title": "Flowmeter drifts on W-07",
              "what": "The W-07 gas flowmeter slowly reads low (fouled sensor); every other number looks normal."},
    "spike": {"device": "W-02", "title": "Sensor glitch on W-02",
              "what": "W-02 emits an occasional 9999 A reading from a loose lug."},
}
TICK_S = 5
RUNNING: dict[str, dict] = {}
_STATE: dict[str, dict] = {}


def _state(sid: str) -> dict:
    st = _STATE.get(sid)
    if st is None:
        seed = int(hashlib.sha1(sid.encode()).hexdigest()[:8], 16)
        st = {"rng": {s[0]: np.random.default_rng(seed + i) for i, s in enumerate(STATIONS)},
              "seq": dict.fromkeys((s[0] for s in STATIONS), 1),
              "arc": {s[0]: {"joint": 0, "pass": 1, "left": 0, "off": 0} for s in STATIONS},
              "drift": 1.0}
        _STATE[sid] = st
    return st


def forget(sid: str) -> None:
    _STATE.pop(sid, None)
    RUNNING.pop(sid, None)


def _device_batch(sid: str, dev: str, proc: str, nominal_gas: float, t0, faults: dict, tick: int) -> list[dict]:
    st = _state(sid)
    rng, arc = st["rng"][dev], st["arc"][dev]
    base = PROCESS[proc]
    out = []
    for i in range(TICK_S):
        if arc["off"] > 0:
            arc["off"] -= 1
            continue
        if arc["left"] <= 0:
            if arc["joint"] == 0 or arc["pass"] >= 2:
                arc["joint"] += 1
                arc["pass"] = 1
            else:
                arc["pass"] += 1
            arc["left"] = int(rng.integers(26, 41))
        arc["left"] -= 1
        if arc["left"] == 0:
            arc["off"] = int(rng.integers(3, 8))
        gas = nominal_gas + rng.normal(0, 0.45)
        if rng.random() < 0.012:
            gas = nominal_gas * rng.uniform(0.4, 0.6)
        if faults.get("drift") and dev == SCENARIOS["drift"]["device"]:
            gas *= st["drift"]
        s = {
            "seq": st["seq"][dev],
            "ts": (t0 + timedelta(seconds=i)).isoformat(),
            "joint_id": f"L-{dev}-{arc['joint']:03d}",
            "pass_no": arc["pass"],
            "amps": round(base["amps"] + rng.normal(0, 3.5), 2),
            "volts": round(base["volts"] + rng.normal(0, 0.28), 2),
            "wfs": round(base["wfs"] + rng.normal(0, base["wfs"] * 0.02), 2),
            "travel": round(base["travel"] + rng.normal(0, 0.12), 3),
            "gas_lpm": round(float(gas), 3),
        }
        st["seq"][dev] += 1
        if faults.get("spike") and dev == SCENARIOS["spike"]["device"] and tick % 3 == 1 and i == 2:
            s["amps"] = 9999.0
        out.append(s)
    if faults.get("fw2") and dev == SCENARIOS["fw2"]["device"]:
        for s in out:
            s["gas_cfh"] = round(s.pop("gas_lpm") / contract.CFH_TO_LPM, 3)
    return out


async def run(sid: str, app, seconds: int) -> None:
    tick_delay = float(os.environ.get("SIM_TICK_DELAY", "0.3"))
    ticks = max(1, seconds // TICK_S)
    if config.SIM_BASE_URL:
        client = httpx.AsyncClient(base_url=config.SIM_BASE_URL, timeout=20)
    else:
        client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://sim", timeout=20)
    try:
        sess = db.one("SELECT sim_now, faults FROM sessions WHERE sid=%s", (sid,))
        faults, t_now = sess["faults"], sess["sim_now"]
        held: list[tuple[str, dict]] = []
        st = _state(sid)
        RUNNING[sid] = {"tick": 0, "ticks": ticks}
        for tick in range(ticks):
            if faults.get("drift"):
                st["drift"] = max(0.45, st["drift"] - 0.05)
            posts = []
            for dev, proc, _, nominal in STATIONS:
                samples = _device_batch(sid, dev, proc, nominal, t_now, faults, tick)
                if not samples:
                    continue
                version = 2 if faults.get("fw2") and dev == SCENARIOS["fw2"]["device"] else 1
                body = {"device_id": dev, "schema_version": version, "samples": samples}
                if faults.get("drop") and dev == SCENARIOS["drop"]["device"] and 2 <= tick <= 7:
                    held.append((dev, body))
                    continue
                posts.append(body)
                if faults.get("dup") and dev == SCENARIOS["dup"]["device"]:
                    posts.append(body)
            await asyncio.gather(*(client.post(f"/api/ingest/{sid}", json=b) for b in posts))
            t_now = t_now + timedelta(seconds=TICK_S)
            db.q("UPDATE sessions SET sim_now=%s, last_seen=now() WHERE sid=%s", (t_now, sid))
            RUNNING[sid]["tick"] = tick + 1
            await asyncio.sleep(tick_delay)
        for _, body in reversed(held):
            await client.post(f"/api/ingest/{sid}", json=body)
        with db.conn() as c:
            ingest.audit(c, sid, "run", f"ran {ticks * TICK_S} line-seconds on 8 devices"
                         + (f", flushed {len(held)} buffered batches late" if held else ""))
    finally:
        await client.aclose()
        RUNNING.pop(sid, None)
        db.q("UPDATE sessions SET sim_running=false WHERE sid=%s", (sid,))

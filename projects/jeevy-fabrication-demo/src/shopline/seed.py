from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np

from shopline import config, db

STATIONS = [
    ("W-01", "GMAW", "Bay 1", 16.0), ("W-02", "GMAW", "Bay 1", 16.0),
    ("W-03", "GMAW", "Bay 2", 16.0), ("W-04", "GMAW", "Bay 2", 16.0),
    ("W-05", "FCAW", "Bay 3", 18.0), ("W-06", "FCAW", "Bay 3", 18.0),
    ("W-07", "GTAW", "Bay 4", 13.0), ("W-08", "GTAW", "Bay 4", 13.0),
]
PROCESS = {
    "GMAW": dict(amps=220.0, volts=24.0, wfs=150.0, travel=5.0),
    "FCAW": dict(amps=260.0, volts=27.0, wfs=110.0, travel=4.5),
    "GTAW": dict(amps=140.0, volts=14.0, wfs=20.0, travel=2.0),
}
DIP_RATE = {"W-05": 0.34, "W-02": 0.14}
JOB_NAMES = [
    "Aircraft tow bar", "Pump skid", "Hydraulic test stand frame", "Tank skid", "Engine stand",
    "Lift frame", "Stair platform", "Hydrant cart", "Pipe rack module", "Ground power unit base",
    "Fuel filter skid", "Wing stand",
]
MATERIALS = ["A36 carbon steel", "304L stainless", "6061 aluminum"]
WELDERS = [f"WLD-{n:02d}" for n in range(1, 11)]


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def _pass_samples(rng, st, base, nominal_gas, dur, travel_joint, instab, dip_rate):
    t = np.arange(dur)
    amps = base["amps"] + rng.normal(0, 3.5, dur) + 6 * np.sin(t / 7.0)
    volts = base["volts"] + rng.normal(0, instab, dur) + np.cumsum(rng.normal(0, instab * 0.15, dur)) * 0.2
    wfs = base["wfs"] * (amps / base["amps"]) + rng.normal(0, base["wfs"] * 0.02, dur)
    travel = travel_joint + rng.normal(0, 0.12 * base["travel"] / 5.0, dur)
    gas = nominal_gas + rng.normal(0, 0.45, dur)
    if rng.random() < dip_rate:
        ln = int(rng.integers(8, 21))
        s = int(rng.integers(0, max(1, dur - ln)))
        gas[s:s + ln] = nominal_gas * rng.uniform(0.35, 0.62) + rng.normal(0, 0.3, ln)
    return amps, volts, wfs, np.clip(travel, 0.5, None), gas


def _features(amps, volts, wfs, travel, gas):
    heat = float(np.mean(volts * amps / (travel * 1000.0)))
    step = float(np.mean(np.abs(np.diff(volts)))) if len(volts) > 1 else 0.0
    return dict(
        gas_dip_frac=float(np.mean(gas < config.GAS_DIP_LPM)), heat=heat, volts_step=step,
        travel=float(np.mean(travel)), amps=float(np.mean(amps)),
    )


def generate():
    rng = np.random.default_rng(config.SEED)
    end = datetime.fromisoformat(config.HISTORY_END)
    day0 = end.replace(hour=7, minute=0, second=0) - timedelta(days=95, hours=14)
    jobs, joints, inspections, samples = [], [], [], []
    stations = {s[0]: s for s in STATIONS}
    n_jobs = 100
    for ji in range(n_jobs):
        jid = f"J-{ji + 1:04d}"
        started = day0 + timedelta(days=ji * 0.95 + float(rng.uniform(0, 0.5)))
        jobs.append((jid, f"{JOB_NAMES[ji % len(JOB_NAMES)]} {2200 + ji * 7}",
                     MATERIALS[ji % 3], started.date()))
        station_pref = rng.choice(len(STATIONS), size=3, replace=False)
        n_joints = int(rng.integers(12, 19))
        t_cursor = started
        job_skill = float(rng.normal(0, 0.25))
        lot = float(rng.normal(0, 1.4))
        amps_off = float(rng.normal(0, 22.0))
        travel_mult = float(rng.normal(1.0, 0.06))
        volts_off = float(rng.normal(0, 1.3))
        for k in range(n_joints):
            sid_ = STATIONS[int(rng.choice(station_pref)) if rng.random() < 0.8 else int(rng.integers(8))][0]
            _, proc, _, nom = stations[sid_]
            base = dict(PROCESS[proc])
            base["amps"] += amps_off
            base["volts"] += volts_off
            base["travel"] *= travel_mult
            welder = WELDERS[int(rng.integers(len(WELDERS)))]
            n_pass = int(rng.integers(1, 4))
            joint_id = f"{jid}-{k + 1:02d}"
            t_cursor = t_cursor + timedelta(minutes=float(rng.uniform(9, 22)))
            travel_joint = base["travel"] * float(np.clip(rng.normal(1.0, 0.1), 0.7, 1.4))
            instab = float(np.exp(rng.normal(np.log(0.28 if proc != "GTAW" else 0.18), 0.45 + job_skill * 0.2)))
            dip_rate = DIP_RATE.get(sid_, 0.045)
            allv = {k2: [] for k2 in ("amps", "volts", "wfs", "travel", "gas")}
            rows = []
            ts = t_cursor
            for p in range(n_pass):
                dur = int(rng.integers(26, 70))
                a, v, w, tr, g = _pass_samples(rng, sid_, base, nom, dur, travel_joint, instab, dip_rate)
                for i in range(dur):
                    rows.append((joint_id, p + 1, ts + timedelta(seconds=i), sid_,
                                 float(a[i]), float(v[i]), float(w[i]), float(tr[i]), float(g[i])))
                ts = ts + timedelta(seconds=dur + int(rng.integers(20, 90)))
                for key, arr in zip(allv, (a, v, w, tr, g), strict=True):
                    allv[key].append(arr)
            cat = {k2: np.concatenate(v2) for k2, v2 in allv.items()}
            f = _features(cat["amps"], cat["volts"], cat["wfs"], cat["travel"], cat["gas"])
            pb = base
            nom_heat = pb["volts"] * pb["amps"] / (pb["travel"] * 1000.0)
            p_por = sigmoid(-4.9 + 21.0 * f["gas_dip_frac"])
            p_lof = sigmoid(-4.6 + 14.0 * max(0.0, 0.88 - f["heat"] / nom_heat) / 0.3 + 6.0 * max(0.0, f["volts_step"] - 0.40))
            p_und = sigmoid(-5.2 + 11.0 * max(0.0, f["heat"] / nom_heat - 1.12) / 0.2 + 1.6 * max(0.0, f["travel"] / pb["travel"] - 1.08) / 0.1)
            p_rand = float(sigmoid(-5.6 + 1.4 * lot))
            u = rng.random(4)
            result = "pass"
            if u[0] < p_por:
                result = "porosity"
            elif u[1] < p_lof:
                result = "lack_of_fusion"
            elif u[2] < p_und:
                result = "undercut"
            elif u[3] < p_rand:
                result = "porosity"
            joints.append((joint_id, jid, sid_, welder, n_pass, t_cursor))
            samples.extend(rows)
            insp_at = ts + timedelta(hours=float(rng.uniform(10, 72)))
            if insp_at <= end:
                inspections.append((joint_id, insp_at, "UT" if proc == "GTAW" else "RT", result))
            t_cursor = ts
    return jobs, joints, inspections, samples


def seed_if_empty() -> bool:
    with db.conn() as c:
        c.execute("SELECT pg_advisory_xact_lock(7732)")
        have = c.execute("SELECT count(*) AS n FROM stations").fetchone()["n"]
        if have:
            return False
        jobs, joints, inspections, samples = generate()
        with c.cursor() as cur:
            cur.executemany("INSERT INTO stations VALUES (%s,%s,%s,%s)", STATIONS)
            cur.executemany("INSERT INTO jobs VALUES (%s,%s,%s,%s)", jobs)
            cur.executemany("INSERT INTO joints VALUES (%s,%s,%s,%s,%s,%s)", joints)
            cur.executemany("INSERT INTO inspections VALUES (%s,%s,%s,%s)", inspections)
            with cur.copy("COPY samples FROM STDIN") as cp:
                for row in samples:
                    cp.write_row(row)
            cur.execute("INSERT INTO samples_naive SELECT * FROM samples")
            cur.execute(db.INDEXES_FAST)
            cur.execute("INSERT INTO meta VALUES ('seeded', now()::text)")
        c.execute("ANALYZE")
    return True

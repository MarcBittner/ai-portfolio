"""Synthetic customer bundle: five exports from one fictional mobile manipulator, each with planted faults.
Deterministic (seeded), so tests and the eval can assert exact counts."""

from __future__ import annotations

import json
import math
import random
from datetime import datetime, timedelta, timezone

BASE_S = 1_794_506_640
DURATION_S = 6


def _arm() -> str:
    rng = random.Random(11)
    lines = ["t_ms,j1_deg,j2_deg,j3_deg,j4_deg,j5_deg,j6_deg,wrench_fz"]
    for i in range(600):
        if 200 <= i < 230:
            continue
        t = i / 100
        j = [round(40 * math.sin(t * (k + 1) * 0.6) + rng.uniform(-0.2, 0.2), 3) for k in range(6)]
        cell = "" if 410 <= i < 415 else j[2]
        ft = round(-3.0 + 0.4 * math.sin(t * 2) + rng.uniform(-0.05, 0.05), 3)
        lines.append(",".join(map(str, [BASE_S * 1000 + i * 10, j[0], j[1], cell, j[3], j[4], j[5], ft])))
    return "\n".join(lines) + "\n"


def _imu() -> str:
    rng = random.Random(12)
    rows = []
    for i in range(1200):
        t = i * 0.005
        rows.append({"ts_ns": BASE_S * 10**9 + 120_000_000 + i * 5_000_000,
                     "accel": {"x": round(0.3 * math.sin(t * 3) + rng.uniform(-0.02, 0.02), 4),
                               "y": round(0.2 * math.cos(t * 2) + rng.uniform(-0.02, 0.02), 4),
                               "z": round(9.81 + rng.uniform(-0.05, 0.05), 4)},
                     "gyro": {"x": round(0.05 * math.sin(t), 4), "y": round(0.04 * math.cos(t), 4), "z": round(0.1 * math.sin(t * 0.5), 4)}})
    rows[800]["accel"]["z"] = 187.3
    for i in (500, 700, 900):
        rows[i], rows[i + 1] = rows[i + 1], rows[i]
    return "\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "\n"


def _camera() -> str:
    lines = ["stamp_ms,frame_file,exposure_us"]
    stamps = [BASE_S + 0.35 + i / 30 for i in range(180)]
    for i in (91, 92):
        stamps[i] = stamps[i - 1]
    for i, s in enumerate(stamps):
        lines.append(f"{s:.4f},cam0/{i:06d}.jpg,{4000 + (i % 7) * 10}")
    return "\n".join(lines) + "\n"


def _lidar() -> str:
    rng = random.Random(14)
    scans = []
    for i in range(60):
        n = 45 if i in (20, 21, 22) else 90
        sec = 0.05 + i / 10
        stamp = _iso_local(BASE_S + sec)
        scans.append({"time": stamp, "ranges": [round(2 + 0.8 * math.sin(k / 9 + i / 20) + rng.uniform(0, 0.05), 2) for k in range(n)]})
    return json.dumps(scans, separators=(",", ":"))


def _iso_local(epoch_s: float) -> str:
    tz = timezone(timedelta(hours=-7))
    return datetime.fromtimestamp(epoch_s, tz).isoformat(timespec="milliseconds")


def _odom() -> str:
    lines = ["boot_t_ms,x,y,theta,v"]
    for i in range(300):
        t = i * 0.02
        lines.append(f"{i * 20},{round(0.4 * t, 4)},{round(0.1 * math.sin(t), 4)},{round(0.05 * t, 4)},0.4")
    return "\n".join(lines) + "\n"


def bundle() -> dict[str, str]:
    return {"arm_joints.csv": _arm(), "imu.jsonl": _imu(), "camera_index.csv": _camera(),
            "lidar_scans.json": _lidar(), "wheel_odom.csv": _odom()}

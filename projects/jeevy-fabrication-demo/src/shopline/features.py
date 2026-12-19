from __future__ import annotations

import hashlib
import time

import numpy as np

from shopline import config, db

FEATURE_SQL = """
WITH steps AS (
  SELECT joint_id, amps, volts, wfs, travel, gas_lpm,
         abs(volts - lag(volts) OVER (PARTITION BY joint_id, pass_no ORDER BY ts)) AS dv
  FROM {table}
  {where}
)
SELECT joint_id,
       count(*)                                  AS n,
       avg(amps)::float8                         AS amps_mean,
       avg(volts)::float8                        AS volts_mean,
       coalesce(avg(dv), 0)::float8              AS volts_step,
       avg(travel)::float8                       AS travel_mean,
       avg(wfs)::float8                          AS wfs_mean,
       avg(gas_lpm)::float8                      AS gas_mean,
       avg((gas_lpm < %(dip)s)::int)::float8     AS gas_dip_frac,
       avg(volts * amps / (travel * 1000))::float8 AS heat_kj_mm
FROM steps
GROUP BY joint_id
"""

HISTORY_SQL = FEATURE_SQL.format(table="samples", where="")
LIVE_SQL = FEATURE_SQL.format(table="live_samples", where="WHERE sid = %(sid)s")

LABELLED_SQL = f"""
SELECT f.*, j.job_id, j.station_id, i.result
FROM ({HISTORY_SQL}) f
JOIN joints j USING (joint_id)
JOIN inspections i USING (joint_id)
ORDER BY f.joint_id
"""

PENDING_SQL = """
SELECT count(*) AS n FROM joints j LEFT JOIN inspections i USING (joint_id) WHERE i.joint_id IS NULL
"""


def live_features(sid: str) -> list[dict]:
    return db.q(LIVE_SQL + " ORDER BY joint_id", {"sid": sid, "dip": config.GAS_DIP_LPM})


def labelled_frame() -> dict:
    rows = db.q(LABELLED_SQL, {"dip": config.GAS_DIP_LPM})
    X = np.array([[r[f] for f in config.FEATURES] for r in rows], dtype=float)
    return {
        "joint_id": [r["joint_id"] for r in rows],
        "job_id": [r["job_id"] for r in rows],
        "station": [r["station_id"] for r in rows],
        "result": [r["result"] for r in rows],
        "y": np.array([1 if r["result"] != "pass" else 0 for r in rows], dtype=int),
        "X": X,
    }


def dataset_hash(frame: dict) -> str:
    h = hashlib.sha256()
    h.update(",".join(config.FEATURES).encode())
    for jid, y, x in zip(frame["joint_id"], frame["y"], frame["X"], strict=True):
        h.update(f"{jid}|{int(y)}|{'|'.join(f'{v:.5f}' for v in x)}\n".encode())
    return h.hexdigest()


def build_frame() -> tuple[dict, float, int]:
    t0 = time.perf_counter()
    frame = labelled_frame()
    ms = (time.perf_counter() - t0) * 1000.0
    pending = db.one(PENDING_SQL)["n"]
    return frame, ms, pending


def _bucket(key: str, salt: str) -> int:
    return int(hashlib.sha1(f"{salt}:{key}".encode()).hexdigest()[:8], 16) % 100


def split(frame: dict, mode: str) -> tuple[np.ndarray, np.ndarray]:
    if mode == "by_job":
        test = np.array([_bucket(j, "job") < 30 for j in frame["job_id"]])
    elif mode == "random_joint":
        test = np.array([_bucket(j, "joint") < 30 for j in frame["joint_id"]])
    else:
        raise ValueError(f"unknown split {mode}")
    return ~test, test


def job_overlap(frame: dict, train: np.ndarray, test: np.ndarray) -> int:
    jobs = np.array(frame["job_id"])
    return len(set(jobs[train]) & set(jobs[test]))

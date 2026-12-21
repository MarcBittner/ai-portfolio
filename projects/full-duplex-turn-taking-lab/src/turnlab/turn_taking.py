"""Streaming turn detector and barge-in handler, one 20 ms frame at a time."""
from __future__ import annotations

import math
import random
from dataclasses import asdict, dataclass

from .calls import FRAME_MS, Call


@dataclass(frozen=True)
class Config:
    vad_threshold: float = 0.5
    endpoint_ms: int = 500
    semantic: bool = False
    incomplete_extra_ms: int = 600
    complete_threshold: float = 0.6
    barge_ms: int = 200
    model_ms: int = 180
    chunk_ms: int = 80

    def to_dict(self):
        return asdict(self)


PRESETS = {
    "baseline": Config(),
    "tuned": Config(vad_threshold=0.75, endpoint_ms=320, semantic=True, incomplete_extra_ms=700, barge_ms=480),
    "eager": Config(vad_threshold=0.75, endpoint_ms=320, semantic=True, incomplete_extra_ms=700, barge_ms=300),
}


def run_call(call: Call, cfg: Config) -> dict:
    t = 0
    speech_ms = 0
    silence_ms = 0
    heard_speech = False
    agent_start = None
    agent_stop = None
    barge_at = None
    complete_ema = 0.0
    model_ms = cfg.model_ms + random.Random(call.id).randint(0, 140)
    endpoint_hit = None
    for v, c in call.frames:
        t += FRAME_MS
        is_speech = v >= cfg.vad_threshold
        complete_ema = 0.7 * complete_ema + 0.3 * c
        if is_speech:
            speech_ms += FRAME_MS
            silence_ms = 0
            heard_speech = True
        else:
            silence_ms += FRAME_MS
            speech_ms = 0
        if call.agent_window:
            in_window = call.agent_window[0] <= t <= call.agent_window[1]
            if in_window and agent_stop is None and speech_ms >= cfg.barge_ms:
                agent_stop = t + cfg.chunk_ms
                barge_at = t
        elif agent_start is None and heard_speech and not is_speech:
            need = cfg.endpoint_ms
            if cfg.semantic and complete_ema < cfg.complete_threshold:
                need += cfg.incomplete_extra_ms
            if silence_ms >= need:
                endpoint_hit = t
                agent_start = t + model_ms + cfg.chunk_ms
    out = {"id": call.id, "klass": call.klass, "frames": len(call.frames)}
    if call.agent_window:
        wanted_stop = call.klass == "real_barge_in"
        stopped = agent_stop is not None
        out |= {
            "agent_stopped": stopped,
            "correct": stopped == wanted_stop,
            "stop_latency_ms": (agent_stop - call.user_onset_ms) if stopped and wanted_stop else None,
            "false_stop": stopped and not wanted_stop,
            "missed_barge_in": wanted_stop and not stopped,
            "barge_detected_at_ms": barge_at,
        }
    else:
        cut_in = agent_start is not None and agent_start - model_ms - cfg.chunk_ms < call.true_end_ms
        out |= {
            "agent_start_ms": agent_start,
            "endpoint_ms": endpoint_hit,
            "cut_in": bool(cut_in),
            "correct": agent_start is not None and not cut_in,
            "response_latency_ms": (agent_start - call.true_end_ms) if agent_start is not None and not cut_in else None,
        }
    return out


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, math.ceil(q * len(xs)) - 1)] if xs else None


def evaluate(calls: list[Call], cfg: Config) -> dict:
    results = [run_call(c, cfg) for c in calls]
    by: dict[str, list[dict]] = {}
    for r in results:
        by.setdefault(r["klass"], []).append(r)
    classes = {}
    for k, rs in by.items():
        lat = [r["response_latency_ms"] for r in rs if r.get("response_latency_ms") is not None]
        stop = [r["stop_latency_ms"] for r in rs if r.get("stop_latency_ms") is not None]
        classes[k] = {
            "n": len(rs),
            "accuracy": round(sum(r["correct"] for r in rs) / len(rs), 3),
            "p50_response_ms": pct(lat, 0.5),
            "p95_response_ms": pct(lat, 0.95),
            "p95_stop_ms": pct(stop, 0.95),
        }
    turn = [r for r in results if "cut_in" in r]
    lat_all = [r["response_latency_ms"] for r in turn if r["response_latency_ms"] is not None]
    barge = [r for r in results if "false_stop" in r]
    return {
        "config": cfg.to_dict(),
        "classes": classes,
        "summary": {
            "cut_in_rate": round(sum(r["cut_in"] for r in turn) / len(turn), 3),
            "p95_response_ms": pct(lat_all, 0.95),
            "p50_response_ms": pct(lat_all, 0.5),
            "false_stop_rate": round(sum(r["false_stop"] for r in barge if r["klass"] != "real_barge_in") / max(1, sum(r["klass"] != "real_barge_in" for r in barge)), 3),
            "missed_barge_in_rate": round(sum(r["missed_barge_in"] for r in barge) / max(1, sum(r["klass"] == "real_barge_in" for r in barge)), 3),
            "p95_stop_ms": classes["real_barge_in"]["p95_stop_ms"],
            "worst_class_accuracy": min(c["accuracy"] for c in classes.values()),
        },
    }


GATE = {"cut_in_rate": 0.05, "false_stop_rate": 0.05, "missed_barge_in_rate": 0.05, "p95_response_ms": 1100, "p95_stop_ms": 1100, "worst_class_accuracy": 0.9}


def gate(ev: dict) -> dict:
    s = ev["summary"]
    checks = []
    for key, limit in GATE.items():
        val = s[key]
        ok = (val is not None and val >= limit) if key == "worst_class_accuracy" else (val is not None and val <= limit)
        checks.append({"metric": key, "value": val, "limit": limit, "direction": ">=" if key == "worst_class_accuracy" else "<=", "pass": ok})
    return {"ship": all(c["pass"] for c in checks), "checks": checks}

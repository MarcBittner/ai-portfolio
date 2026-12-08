"""Deterministic data-quality detectors over a tick list. Each finding names the sequence
number it rests on, so the evidence can be opened in the replay store."""

from __future__ import annotations

import statistics

SPIKE_PCT = 20.0
SILENCE_FACTOR = 12


def detect(ticks: list[dict]) -> list[dict]:
    out: list[dict] = []
    last_px: dict[str, float] = {}
    seen_seq: set[int] = set()
    prev_ts = None
    latest_seq: dict[str, int] = {}
    gaps: dict[str, list[int]] = {}
    for t in ticks:
        sym, seq = t["sym"], t["seq"]
        if seq in seen_seq:
            out.append(_f("duplicate_seq", sym, seq, f"sequence {seq} delivered twice",
                          {"seq": seq}))
        seen_seq.add(seq)
        if t["bid"] > t["ask"]:
            out.append(_f("crossed_quote", sym, seq,
                          f"bid {t['bid']} is above ask {t['ask']}",
                          {"bid": t["bid"], "ask": t["ask"]}))
        if sym in last_px:
            move = (t["last"] - last_px[sym]) / last_px[sym] * 100
            if abs(move) >= SPIKE_PCT:
                out.append(_f("price_spike", sym, seq,
                              f"last moved {move:+.1f} percent from {last_px[sym]} to {t['last']}",
                              {"pct": round(move, 1), "from": last_px[sym], "to": t["last"]}))
        last_px[sym] = t["last"]
        if prev_ts is not None and t["ts"] < prev_ts - 1000:
            behind = round((prev_ts - t["ts"]) / 1000, 1)
            out.append(_f("out_of_order_time", sym, seq,
                          f"timestamp is {behind} s behind the previous tick",
                          {"behind_s": behind}))
        prev_ts = max(prev_ts or t["ts"], t["ts"])
        if sym in latest_seq:
            gaps.setdefault(sym, []).append(seq - latest_seq[sym])
        latest_seq[sym] = seq
    out.extend(_silence(gaps, latest_seq, ticks))
    return sorted(out, key=lambda f: f["seq"])


def _silence(gaps: dict[str, list[int]], latest_seq: dict[str, int],
             ticks: list[dict]) -> list[dict]:
    found = []
    for sym, g in gaps.items():
        med = statistics.median(g)
        worst = max(g)
        if worst >= med * SILENCE_FACTOR:
            at = [i for i, d in enumerate(g) if d == worst][0]
            seqs = [t["seq"] for t in ticks if t["sym"] == sym]
            start = seqs[at]
            found.append(_f("silent_symbol", sym, start,
                            f"{sym} published nothing for {worst} sequence numbers after seq "
                            f"{start} (normal gap {med:.0f})",
                            {"silent_for": worst, "normal_gap": med}))
    return found


def _f(kind: str, sym: str, seq: int, detail: str, facts: dict) -> dict:
    return {"id": f"{kind}:{sym}:{seq}", "kind": kind, "sym": sym, "seq": seq,
            "detail": detail, "facts": {**facts, "seq": seq}}

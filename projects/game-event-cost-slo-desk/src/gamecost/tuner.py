"""Search every candidate setting, optionally replay a model's proposal, and build the
rollout plan."""

from __future__ import annotations

import itertools
import json
import re

from gamecost import llm
from gamecost.pipelines import Pipeline, Setting
from gamecost.replay import CREDITS_PER_HOUR, Rejected, replay, verify

SHARDS = ["on_demand", 1, 2, 4, 8, 12, 16, 24, 32, 40, 48, 56, 64, 80, 96]
FLUSH = [60, 120, 300, 600, 900]
INTERVAL = [1, 2, 5, 10, 15, 30]
SIZES = list(CREDITS_PER_HOUR)
DEBUG_KEEP = [1.0, 0.5, 0.25]
# Among passing settings this close to the cheapest, take the one with most freshness headroom.
NEAR_CHEAPEST = 0.01

SYSTEM = ("You tune AWS and Snowflake settings for a game telemetry pipeline. Reply with one JSON "
          "object only, keys: shards (integer or \"on_demand\"), flush_s (60-900), interval_min "
          "(1-60), size (XSMALL|SMALL|MEDIUM|LARGE|XLARGE), debug_keep (0-1). No prose.")


def search(p: Pipeline) -> dict:
    passed, failed = [], []
    for sh, fl, iv, sz, dk in itertools.product(SHARDS, FLUSH, INTERVAL, SIZES, DEBUG_KEEP):
        if dk < 1.0 and not p.debug_sampling_ok:
            continue
        s = Setting(sh, fl, iv, sz, dk)
        try:
            passed.append(verify(p, s))
        except Rejected as exc:
            r = replay(p, s)
            r["reason"] = str(exc)
            failed.append(r)
    passed.sort(key=lambda r: r["dollars_day"])
    failed.sort(key=lambda r: r["dollars_day"])
    best = None
    if passed:
        floor = passed[0]["dollars_day"] * (1 + NEAR_CHEAPEST)
        best = min((r for r in passed if r["dollars_day"] <= floor),
                   key=lambda r: (r["freshness_p95_min"], r["dollars_day"]))
    start = Setting(**best["setting"]) if best else p.current
    return {"best": best, "passed": len(passed), "failed": len(failed),
            "top": passed[:5], "one_step": one_step(p, start)}


def one_step(p: Pipeline, s: Setting) -> list[dict]:
    """Push each knob one notch cheaper from the chosen setting and say why that is not taken."""
    d = s.as_dict()
    nxt = {
        "shards": [x for x in SHARDS[1:] if isinstance(d["shards"], int) and x < d["shards"]][-1:],
        "flush_s": [x for x in FLUSH if x > d["flush_s"]][:1],
        "interval_min": [x for x in INTERVAL if x > d["interval_min"]][:1],
        "size": [x for x in SIZES if CREDITS_PER_HOUR[x] < CREDITS_PER_HOUR[d["size"]]][-1:],
        "debug_keep": ([x for x in DEBUG_KEEP if x < d["debug_keep"]][:1]
                       if p.debug_sampling_ok else [0.5]),
    }
    out = []
    for knob, vals in nxt.items():
        if not vals:
            continue
        trial = Setting(**{**d, knob: vals[0]})
        try:
            r = verify(p, trial)
            reason = (f"passes at ${r['dollars_day']}/day with freshness p95 "
                      f"{r['freshness_p95_min']} min; the pick costs within 1% and keeps more "
                      "freshness headroom")
        except Rejected as exc:
            reason = str(exc)
        out.append({"knob": knob, "from": d[knob], "to": vals[0], "reason": reason})
    return out


def _prompt(p: Pipeline, base: dict) -> str:
    peak = max(p.hourly())
    return (f"Pipeline {p.name}: {p.purpose}. {p.events_per_day:.3g} events/day, peak hour "
            f"{peak:.3g} events, {p.event_kb} KB each, {int(p.debug_frac * 100)}% debug logs "
            f"(sampling {'allowed' if p.debug_sampling_ok else 'forbidden'}). "
            f"SLO: freshness p95 <= {p.freshness_slo_min:g} min, completeness >= "
            f"{p.completeness_slo:.2%}. A Kinesis shard takes 1000 records/s; traffic bursts "
            f"{p.burst}x the hourly mean. Current: {json.dumps(p.current.as_dict())}, "
            f"${base['dollars_day']}/day, cost by stage {json.dumps(base['cost_by_stage'])}. "
            "Propose the cheapest setting that keeps both SLOs.")


def parse(text: str) -> Setting:
    m = re.search(r"\{.*?\}", text, re.S)
    if not m:
        raise ValueError("no JSON object in the reply")
    d = json.loads(m.group(0))
    sh = d.get("shards")
    if isinstance(sh, str) and sh.strip().lower().replace("-", "_") == "on_demand":
        sh = "on_demand"
    elif isinstance(sh, float) and sh.is_integer():
        sh = int(sh)
    return Setting(shards=sh, flush_s=int(d["flush_s"]), interval_min=int(d["interval_min"]),
                   size=str(d["size"]).upper(), debug_keep=float(d.get("debug_keep", 1.0)))


def ask_model(p: Pipeline, base: dict, visitor: str) -> dict:
    try:
        ans = llm.chat(SYSTEM, _prompt(p, base), visitor=visitor, max_tokens=120)
    except llm.GatewayUnavailable as exc:
        return {"result": None, "raw": "", "tier": "none",
                "label": f"No usable model answer ({exc}). The replay search answered."}
    tier = f"{ans['tier']}: {ans['label'] or ans['model']}"
    try:
        s = parse(ans["text"])
    except (ValueError, KeyError, TypeError) as exc:
        return {"result": None, "raw": ans["text"], "tier": tier,
                "label": f"The model's reply could not be read as a setting ({exc})."}
    try:
        res = verify(p, s)
    except Rejected as exc:
        return {"result": None, "raw": ans["text"], "tier": tier, "proposed": s.as_dict(),
                "label": f"The model proposed {s.label()}; the replay rejected it: {exc}."}
    return {"result": res, "raw": ans["text"], "tier": tier, "proposed": s.as_dict(),
            "label": f"The model ({tier}) proposed {s.label()}; the replay accepted it."}


def rollout(p: Pipeline, s: dict) -> list[dict]:
    stream = p.name.lower().replace("_", "-")
    if s["shards"] == "on_demand":
        tf_stream = 'stream_mode_details { stream_mode = "ON_DEMAND" }'
    else:
        tf_stream = (f'shard_count = {s["shards"]}\n'
                     '  stream_mode_details { stream_mode = "PROVISIONED" }')
    steps = [
        {"step": "Stream and buffer (Terraform plan, reviewed in the pull request)",
         "code": f'resource "aws_kinesis_stream" "{stream}" {{\n  {tf_stream}\n}}\n'
                 f'# firehose extended_s3_configuration: buffering_interval = {s["flush_s"]}'},
        {"step": "Warehouse and merge task",
         "code": f"ALTER WAREHOUSE {p.name}_WH SET WAREHOUSE_SIZE = '{s['size']}';\n"
                 f"ALTER TASK {p.name}_MERGE SET SCHEDULE = '{s['interval_min']} MINUTE';"},
    ]
    if s["debug_keep"] < 1.0:
        steps.append({"step": "Client SDK remote config",
                      "code": f'{{"debug_log_sample_rate": {s["debug_keep"]}}}'})
    steps.append({"step": "Watch for 24 hours, through the next live-ops peak; revert on breach",
                  "code": "CloudWatch WriteProvisionedThroughputExceeded == 0\n"
                          f"SELECT MAX(DATEDIFF('minute', event_ts, loaded_ts)) FROM {p.name} "
                          f"WHERE loaded_ts > DATEADD('hour', -1, CURRENT_TIMESTAMP())  "
                          f"-- must stay <= {p.freshness_slo_min:g}"})
    return steps


def tune(p: Pipeline, use_model: bool, visitor: str = "") -> dict:
    base = replay(p, p.current)
    found = search(p)
    out = {"pipeline": p.name, "current": base, "search": found, "model": None,
           "chosen": None, "rollout": [], "abstain": found["best"] is None}
    if use_model:
        out["model"] = ask_model(p, base, visitor)
    if out["model"] and out["model"]["result"]:
        out["chosen"] = "model"
        pick = out["model"]["result"]
    elif found["best"]:
        out["chosen"] = "search"
        pick = found["best"]
    else:
        return out
    out["pick"] = pick
    out["abstain"] = False
    out["rollout"] = rollout(p, pick["setting"])
    return out

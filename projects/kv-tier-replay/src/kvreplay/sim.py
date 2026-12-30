"""Replays LLM requests against a block-level prefix cache held in three tiers."""

import math
import random
from collections import OrderedDict

BLOCK = 512
BYTES_PER_TOKEN = 2 * 80 * 8 * 128 * 2  # K and V, 80 layers, 8 KV heads of 128, 16 bit
BLOCK_BYTES = BLOCK * BYTES_PER_TOKEN
DRAM_GBPS = 25.0
BOUNCE_GBPS = 12.0
LINKS = {"none": 0.0, "rdma": 25.0, "tcp": 2.5}
MAX_ROWS, MAX_TOKENS = 2000, 200_000

DEFAULTS = {
    "hbm_gb": 40.0,
    "dram_gb": 128.0,
    "nvme_gb": 2000.0,
    "nvme_gbps": 12.0,
    "gds": True,
    "prefill_tps": 12000.0,
    "speed": 1.0,
    "link": "rdma",
    "only_if_faster": True,
}


class BadTrace(ValueError):
    pass


def parse_trace(text):
    """One request per line: seconds,app,session,system_tokens,prompt_tokens."""
    rows, last = [], 0.0
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith(("#", "seconds,")):
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) != 5:
            raise BadTrace(f"line {n}: needs 5 values (seconds,app,session,system_tokens,prompt_tokens), found {len(parts)}")
        try:
            t = float(parts[0])
        except ValueError:
            raise BadTrace(f"line {n}: seconds is not a number") from None
        if not math.isfinite(t) or t < last or t > 1e7:
            raise BadTrace(f"line {n}: seconds must be 0 or more, not above 10000000, and never go back")
        nums = []
        for name, raw in (("system_tokens", parts[3]), ("prompt_tokens", parts[4])):
            if not (raw.isascii() and raw.isdigit() and len(raw) <= 7 and int(raw) <= MAX_TOKENS):
                raise BadTrace(f"line {n}: {name} must be a whole number from 0 to {MAX_TOKENS}")
            nums.append(int(raw))
        if nums[0] > nums[1] or nums[1] == 0:
            raise BadTrace(f"line {n}: system_tokens cannot exceed prompt_tokens, and prompt_tokens cannot be 0")
        rows.append((t, parts[1][:40], parts[2][:40], nums[0], nums[1]))
        last = t
        if len(rows) > MAX_ROWS:
            raise BadTrace(f"trace: {MAX_ROWS} requests at most")
    if not rows:
        raise BadTrace("trace: no requests in it")
    return rows


def sample_trace(seed=7, count=700):
    """A made-up busy period: a few apps with long system prompts and many returning sessions."""
    rng = random.Random(seed)
    apps = {"support-bot": 6144, "code-agent": 14336, "doc-search": 3072, "sales-assist": 4096, "report-writer": 9216}
    live, rows, t, made = [], [], 0.0, 0
    for _ in range(count):
        t += rng.expovariate(1.1)
        if not live or (len(live) < 90 and rng.random() < 0.18):
            app = rng.choice(list(apps))
            made += 1
            live.append([app, f"s{made}", apps[app] + rng.randrange(1024, 8192)])
        s = rng.choice(live)
        rows.append((round(t, 2), s[0], s[1], apps[s[0]], s[2]))
        s[2] += rng.randrange(600, 4200)
        if s[2] > 60_000:
            live.remove(s)
    return rows


def as_csv(rows):
    return "seconds,app,session,system_tokens,prompt_tokens\n" + "\n".join(",".join(map(str, r)) for r in rows)


class Cache:
    def __init__(self, sizes_gb):
        self.tiers = [(name, int(gb * 1e9 // BLOCK_BYTES), OrderedDict()) for name, gb in sizes_gb]

    def find(self, key):
        for name, _, held in self.tiers:
            if key in held and not held:
                return name
        return None

    def put(self, key):
        for _, _, held in self.tiers:
            held.pop(key, None)
        for _, room, held in self.tiers:
            if not room:
                continue
            held[key] = None
            held.move_to_end(key)
            if len(held) <= room:
                return
            key, _ = held.popitem(last=False)


def keys(row):
    _, app, session, system, prompt = row
    shared = system // BLOCK
    return [("a", app, i) if i < shared else ("s", app, session, i) for i in range(prompt // BLOCK)]


def run(rows, cfg):
    cache = Cache((("hbm", cfg["hbm_gb"]), ("dram", cfg["dram_gb"]), ("nvme", cfg["nvme_gb"])))
    nvme = cfg["nvme_gbps"] if cfg["gds"] else 1 / (1 / cfg["nvme_gbps"] + 1 / BOUNCE_GBPS)
    cost = {"hbm": 0.0, "dram": BLOCK_BYTES / (DRAM_GBPS * 1e9), "nvme": BLOCK_BYTES / (nvme * 1e9)}
    recompute = BLOCK / cfg["prefill_tps"]
    link = LINKS[cfg["link"]] * 1e9
    free_at, out, busy = 0.0, [], 0.0
    for row in rows:
        arrive = row[0] / cfg["speed"]
        chain = keys(row)
        blocks, matched, load, reused = [], True, 0.0, 0
        for key in chain:
            tier = cache.find(key) if matched else None
            matched = tier is not None
            if tier is None:
                blocks.append("new")
            elif cfg["only_if_faster"] and cost[tier] > recompute:
                blocks.append("skipped")
            else:
                blocks.append(tier)
                load += cost[tier]
                reused += 1
        prefill = (row[4] - reused * BLOCK) / cfg["prefill_tps"]
        start = max(arrive, free_at)
        free_at = start + load + prefill
        busy += prefill
        handoff = row[4] * BYTES_PER_TOKEN / link if link else 0.0
        out.append({"app": row[1], "session": row[2], "tokens": row[4], "wait_s": start - arrive, "load_s": load, "prefill_s": prefill, "handoff_s": handoff, "ttft_s": start - arrive + load + prefill + handoff, "blocks": blocks})
        # Tail first, so the start of a prompt is the last part to be evicted.
        for key in reversed(chain):
            cache.put(key)
    return {"requests": out, "gpu_s": busy, "summary": summary(rows, out, busy)}


def pick(values, q):
    values = sorted(values)
    return values[max(0, math.ceil(q * len(values)) - 1)]


def summary(rows, out, busy):
    total = sum(r[4] for r in rows)
    share = {t: sum(r["blocks"].count(t) for r in out) * BLOCK / total for t in ("hbm", "dram", "nvme")}
    ttft = [r["ttft_s"] for r in out]
    return {"share": share, "hit": sum(share.values()), "p50_s": pick(ttft, 0.5), "p95_s": pick(ttft, 0.95), "gpu_s": busy}


def compare(rows, cfg):
    none = {"hbm_gb": 0.0, "dram_gb": 0.0, "nvme_gb": 0.0}
    steps = [
        ("none", "No KV reuse", none),
        ("hbm", "GPU memory only", {"dram_gb": 0.0, "nvme_gb": 0.0}),
        ("dram", "+ host memory", {"nvme_gb": 0.0}),
        ("bounce", "+ NVMe through the CPU", {"gds": False}),
        ("gds", "+ NVMe straight to GPU (GDS)", {"gds": True}),
    ]
    setups, details = [], {}
    for key, label, over in steps:
        r = run(rows, dict(cfg, **over))
        setups.append({"key": key, "label": label, **r["summary"]})
        details[key] = r["requests"]
    return {"setups": setups, "details": details, "break_even_gbps": BYTES_PER_TOKEN * cfg["prefill_tps"] / 1e9, "block_mb": BLOCK_BYTES / 1e6, "count": len(rows)}

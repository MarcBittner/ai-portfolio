"""Every number on the page comes from here: simple, stated formulas, meant to be checked against a benchmark."""
import math
import re
import statistics

MODELS = {
    "dense-70": {"label": "Dense, 70B parameters", "params": 70, "active": 70, "layers": 80, "kv_heads": 8,
                 "head_dim": 128, "hidden": 8192, "experts": 0, "experts_used": 0},
    "moe-230": {"label": "Mixture of experts, 230B total, 24B active", "params": 230, "active": 24, "layers": 60,
                "kv_heads": 8, "head_dim": 128, "hidden": 4096, "experts": 128, "experts_used": 8},
    "moe-670": {"label": "Mixture of experts, 670B total, 40B active", "params": 670, "active": 40, "layers": 62,
                "kv_heads": 16, "head_dim": 128, "hidden": 7168, "experts": 256, "experts_used": 8},
}
# Generic accelerator classes with round, made-up figures: memory GiB, memory GB/s, dense FP8 TFLOP/s, $ per hour.
GPUS = {
    "g48": {"label": "48 GiB class", "mem": 48, "bw": 860, "tflops": 350, "price": 1.1},
    "g80": {"label": "80 GiB class", "mem": 80, "bw": 2000, "tflops": 700, "price": 2.2},
    "g141": {"label": "141 GiB class", "mem": 141, "bw": 4800, "tflops": 900, "price": 3.4},
    "g192": {"label": "192 GiB class", "mem": 192, "bw": 5300, "tflops": 1100, "price": 3.1},
}
PRECISIONS = [("fp16", "FP16/BF16", 2.0, 3), ("fp8", "FP8", 1.0, 2), ("int4", "INT4", 0.55, 1)]
BW_EFFICIENCY = 0.6
COMPUTE_EFFICIENCY = 0.5
MEM_USABLE = 0.92
RUNTIME_GIB = 2.0
NODE_LATENCY_US = 25.0
GPU_LATENCY_US = 6.0
HEADROOM = 0.8
MAX_BATCH = 512
GIB = 1024**3


def weights_gib(m, bytes_per_param):
    return m["params"] * 1e9 * bytes_per_param / GIB


def kv_bytes_per_token(m):
    return 2 * m["layers"] * m["kv_heads"] * m["head_dim"] * 2


def touched_params(m, batch):
    """Billions of parameters read in one decode step: a bigger batch wakes more experts."""
    if not m["experts"]:
        return m["params"]
    share = 1 - (1 - m["experts_used"] / m["experts"]) ** batch
    shared = max(0.0, m["active"] - (m["params"] - m["active"]) * m["experts_used"] / (m["experts"] - m["experts_used"]))
    return shared + (m["params"] - shared) * share


def flops(g, bytes_per_param):
    """FP16 arithmetic runs at half the FP8 rate."""
    return g["tflops"] * 1e12 * COMPUTE_EFFICIENCY * (0.5 if bytes_per_param >= 2 else 1.0)


def step_seconds(s, bytes_per_param, tp, pp, batch):
    m, g = s["model"], s["gpu"]
    context = s["prompt_tokens"] + s["output_tokens"] / 2
    read = touched_params(m, batch) * 1e9 * bytes_per_param + batch * context * kv_bytes_per_token(m)
    memory = read / (tp * g["bw"] * 1e9 * BW_EFFICIENCY)
    compute = batch * 2 * m["active"] * 1e9 / (tp * flops(g, bytes_per_param))
    link = 0.0
    if tp > 1:
        link = m["layers"] * (GPU_LATENCY_US * 1e-6 + batch * m["hidden"] * 2 / (s["gpu_link_gb"] * 1e9))
    if pp > 1:
        link += (pp - 1) * (NODE_LATENCY_US * 1e-6 + batch * m["hidden"] * 2 / (s["node_link_gbit"] / 8 * 1e9))
    return max(memory, compute) + link


def timing(s, bytes_per_param, tp, pp, batch):
    """TPOT (s), TTFT (s), tokens/s for one replica holding `batch` requests."""
    m, g = s["model"], s["gpu"]
    prefill = s["prompt_tokens"] * 2 * m["active"] * 1e9 / (tp * pp * flops(g, bytes_per_param))
    step = step_seconds(s, bytes_per_param, tp, pp, batch)
    arrivals = batch / (prefill + s["output_tokens"] * step)
    busy = arrivals * prefill
    if busy >= 0.95:
        return None
    ttft = prefill / (1 - busy) + step
    # Prefill steals time from decoding.
    tpot = step / (1 - busy)
    return tpot, ttft, batch / tpot


def meets(s, t):
    return t is not None and t[0] * 1000 <= s["tpot_ms"] and t[1] * 1000 <= s["ttft_ms"]


def evaluate(s, precision, tp, pp, factor=1.0):
    key, label, bpp, quality = precision
    g = s["gpu"]
    gpus = tp * pp
    plan = {"id": f"{key}-tp{tp}-pp{pp}", "precision": key, "precision_label": label, "tp": tp, "pp": pp,
            "quality": quality, "gpus_per_replica": gpus}
    usable = g["mem"] * MEM_USABLE - RUNTIME_GIB
    weights = weights_gib(s["model"], bpp) / gpus
    per_seq = (s["prompt_tokens"] + s["output_tokens"]) * kv_bytes_per_token(s["model"]) / GIB
    room = int(max(0.0, usable - weights) * gpus / per_seq)
    plan.update(weights_per_gpu=round(weights, 1), usable_per_gpu=round(usable, 1), kv_room=room)
    if weights >= usable:
        plan["reject"] = f"weights need {weights:.0f} GiB per GPU, {usable:.0f} GiB are usable"
        return plan
    if room < 1:
        plan["reject"] = "weights fit but there is no room left for one request's KV cache"
        return plan

    def at(batch):
        t = timing(s, bpp, tp, pp, batch)
        if t and factor != 1.0:
            t = (t[0] * factor, t[1] * factor, t[2] / factor)
        return t

    low, high = 0, min(room, MAX_BATCH)
    while low < high:
        mid = (low + high + 1) // 2
        low, high = (mid, high) if meets(s, at(mid)) else (low, mid - 1)
    if not low:
        t = at(1)
        plan["reject"] = ("cannot meet the latency targets even with one request"
                          + (f" (TTFT {t[1] * 1000:.0f} ms, TPOT {t[0] * 1000:.0f} ms)" if t else ""))
        return plan
    offered = max(1, int(low * HEADROOM))
    tpot, ttft, rate = at(offered)
    replicas = s["gpus_total"] // gpus
    need = math.ceil(s["concurrency"] / offered)
    used = min(need, replicas)
    total_rate = rate * used
    limit = "KV cache memory" if low >= room else ("batch cap" if low >= MAX_BATCH else "latency target")
    plan.update(batch=offered, batch_limit=limit, batch_max=low, replicas=used, replicas_possible=replicas,
                replicas_needed=need, meets_demand=need <= replicas, concurrency=offered * used,
                tpot_ms=round(tpot * 1000, 1), ttft_ms=round(ttft * 1000), tokens_per_s=round(total_rate),
                gpus_used=used * gpus, usd_per_hour=round(used * gpus * g["price"], 2),
                usd_per_million=round(used * gpus * g["price"] / (total_rate * 3600) * 1e6, 3))
    return plan


def candidates(s):
    for precision in PRECISIONS:
        if precision[3] < s["floor"]:
            continue
        for pp in (1, 2, 4):
            if pp > s["nodes"]:
                continue
            for tp in (1, 2, 4, 8, 16):
                if tp <= s["gpus_per_node"] and tp * pp <= s["gpus_total"] and (pp == 1 or tp == s["gpus_per_node"]):
                    yield precision, tp, pp


def rank(plan):
    if plan["meets_demand"]:
        return (0, -plan["quality"], plan["usd_per_hour"], plan["pp"], plan["tpot_ms"])
    return (1, -plan["concurrency"], -plan["quality"], plan["pp"], plan["tpot_ms"])


def runtime(s, p):
    if p["pp"] > 1:
        return "vLLM", "spans nodes, so start where pipeline parallelism is supported, then measure an alternative"
    if s["model"]["experts"] and p["tp"] > 1:
        return "SGLang", "sharded mixture of experts: benchmark it against vLLM before choosing"
    if s["prompt_tokens"] >= 4000 and s["shared_prefix"]:
        return "SGLang", "long shared prompts, so prefix caching decides it: benchmark against vLLM"
    return "vLLM", "plain single-node serving: the simplest runtime to operate, until a benchmark says otherwise"


def command(s, p):
    lines = ["vllm serve <your-model>", f"--tensor-parallel-size {p['tp']}"]
    if p["pp"] > 1:
        lines.append(f"--pipeline-parallel-size {p['pp']}")
    if p["precision"] != "fp16":
        lines[0] = f"vllm serve <your-model-{p['precision']}-checkpoint>"
    lines += [f"--max-num-seqs {p['batch']}", f"--max-model-len {s['prompt_tokens'] + s['output_tokens']}",
              f"--gpu-memory-utilization {MEM_USABLE}"]
    return " \\\n  ".join(lines)


def precision_reason(s, p, good, rejected):
    chosen = f"{p['precision_label']}. "
    higher = max((q for _, _, _, q in PRECISIONS if q > p["quality"]), default=None)
    if higher is None:
        return chosen + "The highest precision there is, so no quality risk from quantisation."
    label = next(name for _, name, _, q in PRECISIONS if q == higher)
    ran = [g for g in good if g["quality"] == higher]
    if ran:
        most = max(g["concurrency"] for g in ran)
        return chosen + f"{label} fits but reaches only {most} of the {s['concurrency']} requests."
    tried = [r for r in rejected if r["quality"] == higher]
    if tried:
        widest = max(tried, key=lambda r: r["gpus_per_replica"])
        return chosen + f"{label} is ruled out: {widest['why']}."
    return chosen + "Higher precision is below the floor you set."


def reasons(s, p, good, rejected):
    m = s["model"]
    out = []
    out.append(["Precision", precision_reason(s, p, good, rejected)])
    out.append(["Memory", (f"Weights take {p['weights_per_gpu']} of {p['usable_per_gpu']} usable GiB per GPU. "
                f"KV cache has room for {p['kv_room']} requests of "
                f"{s['prompt_tokens'] + s['output_tokens']} tokens per replica.")])
    split = f"Tensor parallel {p['tp']}: stays inside one node, where the links are fast." if p["tp"] > 1 else \
        "One GPU per copy of the model: no traffic between GPUs."
    if p["pp"] > 1:
        split += f" Pipeline parallel {p['pp']}: one node cannot hold or serve it, so layers are cut across nodes."
    elif s["nodes"] > 1:
        split += " No pipeline split: nodes run separate replicas, so one node failing does not stop the service."
    if m["experts"]:
        split += " Expert parallelism is not modelled: benchmark it where the experts are sharded."
    out.append(["Parallelism", split])
    out.append(["Batching", (f"Offer {p['batch']} concurrent requests per replica: {int(HEADROOM * 100)}% of the "
                f"{p['batch_max']} that the {p['batch_limit']} allows.")])
    name, why = runtime(s, p)
    out.append(["Runtime", f"{name}: {why}."])
    if p["meets_demand"]:
        out.append(["Replicas", (f"{p['replicas']} of {p['replicas_possible']} possible cover "
                    f"{s['concurrency']} requests in flight.")])
    else:
        out.append(["Replicas", (f"All {p['replicas']} give {p['concurrency']} requests; {s['concurrency']} were asked "
                    f"for. {p['replicas_needed'] - p['replicas']} more replicas or a smaller model are needed.")])
    return out


def scenario(req):
    s = dict(req)
    s["model"] = MODELS[req["model"]]
    s["gpu"] = GPUS[req["gpu"]]
    s["gpus_total"] = req["gpus_per_node"] * req["nodes"]
    s["floor"] = {k: q for k, _, _, q in PRECISIONS}[req["lowest_precision"]]
    return s


def plan(req, factor=1.0):
    s = scenario(req)
    good, rejected = [], []
    for c in candidates(s):
        p = evaluate(s, *c, factor=factor)
        if "reject" in p:
            rejected.append({"id": p["id"], "precision_label": p["precision_label"], "quality": p["quality"],
                             "tp": p["tp"], "pp": p["pp"], "gpus_per_replica": p["gpus_per_replica"],
                             "why": p["reject"]})
        else:
            good.append(p)
    good.sort(key=rank)
    out = {"plans": good[:6], "rejected": rejected, "tried": len(good) + len(rejected)}
    if good:
        best = good[0]
        out["best"] = best["id"]
        out["reasons"] = reasons(s, best, good, rejected)
        out["command"] = command(s, best)
        out["record"] = record(req, s, out, best, factor)
    return out


def record(req, s, out, p, factor):
    head = [(f"Serving decision: {s['model']['label']} on {req['nodes']} node(s) x {req['gpus_per_node']} "
            f"{s['gpu']['label']}"),
            (f"Workload: {req['prompt_tokens']} in / {req['output_tokens']} out tokens, {req['concurrency']} in flight; "
            f"targets TTFT {req['ttft_ms']} ms, TPOT {req['tpot_ms']} ms"),
            (f"Plan: {p['precision_label']}, TP {p['tp']}, PP {p['pp']}, {p['replicas']} replica(s), "
            f"{p['batch']} requests each"),
            f"Modelled: TTFT {p['ttft_ms']} ms, TPOT {p['tpot_ms']} ms, {p['tokens_per_s']} output tokens/s"
            + (f" (corrected by a measured factor of {factor:.2f})" if factor != 1.0 else "")]
    head += [f"{k}: {v}" for k, v in out["reasons"]]
    head.append("Status: an estimate. Promise nothing to a customer before a benchmark of this exact plan.")
    return "\n".join(head)


def parse_bench(text):
    rows = []
    for n, line in enumerate(text.strip().splitlines(), 1):
        parts = [x for x in re.split(r"[,;\s]+", line.strip()) if x]
        if not parts or (n == 1 and not parts[0].replace(".", "").isdigit()):
            continue
        try:
            conc, ttft, tpot = float(parts[0]), float(parts[1]), float(parts[2])
        except (ValueError, IndexError):
            raise ValueError(f"line {n}: expected concurrency, TTFT ms, TPOT ms") from None
        if not (1 <= conc <= 100_000 and 0 < ttft < 1e7 and 0 < tpot < 1e6 and conc == int(conc)):
            raise ValueError(f"line {n}: a value is out of range")
        rows.append((int(conc), ttft, tpot))
    if len(rows) < 2:
        raise ValueError("paste at least two measured concurrency levels")
    if len(rows) > 50:
        raise ValueError("at most 50 lines")
    return sorted(rows)


def check(req, plan_id, bench):
    s = scenario(req)
    chosen = next((c for c in candidates(s) if f"{c[0][0]}-tp{c[1]}-pp{c[2]}" == plan_id), None)
    if not chosen:
        raise ValueError("that plan is not possible on this hardware: run the plan again")
    (_, _, bpp, _), tp, pp = chosen
    rows, ratios = [], []
    for conc, ttft, tpot in parse_bench(bench):
        t = timing(s, bpp, tp, pp, conc)
        model_tpot = t[0] * 1000 if t else None
        if model_tpot:
            ratios.append(tpot / model_tpot)
        rows.append({"concurrency": conc, "ttft_ms": ttft, "tpot_ms": tpot,
                     "model_tpot_ms": round(model_tpot, 1) if model_tpot else None,
                     "off_percent": round((tpot / model_tpot - 1) * 100) if model_tpot else None,
                     "ok": ttft <= req["ttft_ms"] and tpot <= req["tpot_ms"]})
    # A level that passes above a level that failed is not to be trusted.
    passed = 0
    for r in rows:
        if not r["ok"]:
            break
        passed = r["concurrency"]
    promise = int(passed * HEADROOM)
    factor = round(statistics.median(ratios), 2) if ratios else 1.0
    if not passed:
        verdict = "Promise nothing: the lowest measured level already misses a target."
    elif passed == rows[-1]["concurrency"]:
        verdict = (f"Promise up to {promise} concurrent requests per replica. Every level passed, so the limit was "
                   "not found: measure higher before raising it.")
    else:
        verdict = (f"Promise up to {promise} concurrent requests per replica: {passed} passed, "
                   f"the next level did not, and {round((1 - HEADROOM) * 100)}% is held back.")
    drift = ""
    if abs(factor - 1) > 0.15:
        drift = (f"The estimate is off: measured TPOT is {factor}x the model. Find out why before trusting other "
                 "plans, or re-rank them with this factor.")
    return {"rows": rows, "promise": promise, "passed": passed, "factor": factor, "verdict": verdict, "drift": drift}


DEFAULTS = {"model": "dense-70", "gpu": "g80", "gpus_per_node": 8, "nodes": 2, "lowest_precision": "fp8",
            "prompt_tokens": 2000, "output_tokens": 400, "concurrency": 60, "ttft_ms": 1500, "tpot_ms": 50,
            "gpu_link_gb": 400, "node_link_gbit": 400, "shared_prefix": False}


def sample_bench():
    """Made-up measurements for the default plan: slower than the model, with a knee at high load."""
    out = plan(DEFAULTS)
    p = out["plans"][0]
    s = scenario(DEFAULTS)
    bpp = next(x[2] for x in PRECISIONS if x[0] == p["precision"])
    lines = ["concurrency, ttft_ms, tpot_ms"]
    top = p["batch"]
    for share, slow, wait in ((0.25, 1.22, 1.3), (0.5, 1.25, 1.4), (0.75, 1.27, 1.5), (1.0, 1.3, 1.7), (1.5, 2.6, 6.0)):
        n = max(1, round(top * share))
        t = timing(s, bpp, p["tp"], p["pp"], n) or timing(s, bpp, p["tp"], p["pp"], top)
        lines.append(f"{n}, {t[1] * 1000 * wait:.0f}, {t[0] * 1000 * slow:.1f}")
    return "\n".join(lines)

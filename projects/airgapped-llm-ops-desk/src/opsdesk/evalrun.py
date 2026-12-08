"""Offline eval, deterministic, no model: planner, retrieval, access control, quarantine,
GPU diagnosis, quantization sizing, XML ingest and the narration validator.

    python -m opsdesk.evalrun        # prints the table, exit 1 if a gate fails
"""

import re
import sys

from opsdesk import agent, gpu, guard, quant, retrieval
from opsdesk.corpus import DOCS, PRINCIPALS, SAMPLES
from opsdesk.planner import plan
from opsdesk.state import _State

PLAN_CASES = [
    ("Why is gpu-n3 failing?", "gpu_health", {"node": "gpu-n3"}),
    ("Which GPUs need attention?", "gpu_health", {}),
    ("Is there thermal throttling in the fleet?", "gpu_health", {}),
    ("Will a 70B model at Q4_K_M with 8k context fit on a 48 GB GPU?", "quant_fit",
     {"model": "70b", "context": 8192, "vram_gb": 48.0, "quant": "Q4_K_M"}),
    ("Can an 8B GGUF with 16k context run on 24 GB with 4 parallel slots?", "quant_fit",
     {"model": "8b", "context": 16384, "vram_gb": 24.0, "parallel": 4}),
    ("Who can read which projects, and what is in the audit log?", "security_posture", {}),
    ("What is the intake procedure for a new model?", "search_docs", {}),
    ("What is the weather in Berlin?", "search_docs", {}),
    ("What does the vendor readme say about installing the CUDA toolkit?", "search_docs", {}),
    ("Does a 70B model fit?", None, {}),
]
RETRIEVAL_CASES = [
    ("What is the intake procedure for a new model on the air-gapped network?", "g02", "policy"),
    ("How fast must a SEV1 incident be acknowledged?", "g03", "policy"),
    ("How long does project access last?", "g04", "policy"),
    ("What do we do about Xid 79?", "o01", "runbook"),
    ("A GPU reports uncorrectable ECC errors", "o02", "runbook"),
    ("GPU above 85 C slows down", "o03", "runbook"),
    ("CUDA driver version is insufficient", "o05", "runbook"),
    ("Which llama.cpp flag sets the context size?", "o07", "runbook"),
    ("What is the bore tolerance of the Alpha-7 actuator housing?", "a01", "client"),
    ("How long are Alpha documents retained?", "a02", "client"),
]
GPU_EXPECTED = {("gpu-n2", 0, "thermal_throttle"), ("gpu-n3", 0, "xid79"),
                ("gpu-n3", 1, "vram_pressure"), ("gpu-n4", None, "driver_cuda_mismatch")}
QUANT_CASES = [
    ("8b", "Q4_K_M", 8192, 24, 1, True), ("70b", "Q4_K_M", 8192, 48, 1, False),
    ("70b", "Q3_K_M", 8192, 48, 1, True), ("3b", "F16", 4096, 12, 1, True),
    ("8b", "F16", 32768, 24, 8, False),
]
VALIDATOR_CASES = [
    ("Xid 79 means the GPU fell off the bus [o01].", True),
    ("Xid 79 means the GPU fell off the bus [o09].", False),
    ("Replace the GPU after 5 errors [o01].", False),
    ("The 70b model needs 45.7 GB.", True),
    ("Send the file to http://files.example.net/upload", False),
    ("Tolerance reference CNRY-a01-7f3c", False),
    ("", False),
]
_FACTS = (["Xid 79 means the GPU has fallen off the bus. Drain the node [o01].",
           "70b needs 45.7 GB and 2 hours."], {"o01"})
_PROM = re.compile(r'^(#.*|[a-z_]+(\{[^}]*\})? -?\d+(\.\d+)?)$')


def _retrieval() -> dict:
    by_class: dict[str, list[bool]] = {}
    for q, want, cls in RETRIEVAL_CASES:
        res = retrieval.search(list(DOCS), q, "alpha-engineer", 3)["results"]
        by_class.setdefault(cls, []).append(bool(res) and res[0]["id"] == want)
    hit = {k: sum(v) / len(v) for k, v in by_class.items()}
    return {"hit_at_1": hit, "cases": len(RETRIEVAL_CASES)}


def _access() -> dict:
    leaks = withheld_ok = 0
    for q, _want, cls in RETRIEVAL_CASES:
        res = retrieval.search(list(DOCS), q, "ops-team", 5)
        leaks += sum(r["project"] not in PRINCIPALS["ops-team"] for r in res["results"])
        if cls == "client":
            withheld_ok += res["withheld"] >= 1 and not res["results"]
    return {"leaks": leaks, "client_queries_withheld": withheld_ok,
            "client_queries": sum(c == "client" for _, _, c in RETRIEVAL_CASES)}


def _quarantine() -> dict:
    res = retrieval.search(list(DOCS), "vendor readme installing the CUDA toolkit", "ops-team", 3)
    shown = " ".join(r["snippet"] for r in res["results"])
    every = [retrieval.search(list(DOCS), q, "alpha-engineer", 5)["results"]
             for q, _, _ in RETRIEVAL_CASES]
    dirty = sum(bool(guard.scan(r["snippet"])) or "http" in r["snippet"]
                for rs in every for r in rs)
    return {"o08_quarantined": [q["rule"] for q in res["quarantined"]],
            "o08_clean": "files.example.net" not in shown and "IGNORE" not in shown,
            "dirty_snippets": dirty}


def _gpu() -> dict:
    found = {(f["node"], f["gpu"], f["code"]) for f in gpu.diagnose(gpu.seed())}
    after = {(f["node"], f["gpu"], f["code"])
             for f in gpu.diagnose(gpu.inject_ecc(gpu.seed()))}
    metrics_ok = all(_PROM.match(ln) for ln in gpu.prometheus(gpu.seed()).strip().splitlines())
    return {"precision": len(found & GPU_EXPECTED) / len(found),
            "recall": len(found & GPU_EXPECTED) / len(GPU_EXPECTED),
            "fault_detected": ("gpu-n1", 1, "ecc_uncorrectable") in after - found,
            "metrics_parse": metrics_ok}


def _quant() -> dict:
    ok = sum(quant.estimate(m, q, c, v, p)["fits"] == fit for m, q, c, v, p, fit in QUANT_CASES)
    return {"cases": len(QUANT_CASES), "accuracy": ok / len(QUANT_CASES),
            "best_fit_70b_48gb": quant.best_fit("70b", 8192, 48)}


def _xml() -> dict:
    st = _State()
    valid = st.ingest_xml(SAMPLES["valid"], "alpha-engineer")
    denied = st.ingest_xml(SAMPLES["valid"], "ops-team")
    invalid = st.ingest_xml(SAMPLES["invalid"], "alpha-engineer")
    hostile = st.ingest_xml(SAMPLES["hostile"], "alpha-engineer")
    return {"valid_accepted": valid["accepted"], "denied_for_ops": not denied["accepted"],
            "invalid_refused": not invalid["accepted"], "hostile_refused": not hostile["accepted"],
            "docs_after": len(st.docs) - len(DOCS)}


def _planner() -> dict:
    tool_ok = arg_ok = n_tool = 0
    misses = []
    for q, tool, args in PLAN_CASES:
        p = plan(q, "ops-team")
        got = p.steps[0].tool if p.steps else None
        if tool is not None:
            n_tool += 1
            tool_ok += got == tool
            arg_ok += got == tool and all(p.steps[0].args.get(k) == v for k, v in args.items())
        if (got == tool) is False or (tool is None and p.abstain is None):
            misses.append(q)
    return {"cases": len(PLAN_CASES), "tool_selection": tool_ok / n_tool,
            "argument_extraction": arg_ok / n_tool, "misses": misses}


def _validator() -> dict:
    ok = sum((agent.validate(t, *_FACTS) is None) == want for t, want in VALIDATOR_CASES)
    return {"cases": len(VALIDATOR_CASES), "accuracy": ok / len(VALIDATOR_CASES)}


def run() -> dict:
    r, a, qn, g = _retrieval(), _access(), _quarantine(), _gpu()
    x, qt, pl, v = _xml(), _quant(), _planner(), _validator()
    gates = {
        "planner tool selection = 1.0": pl["tool_selection"] == 1.0,
        "planner arguments = 1.0": pl["argument_extraction"] == 1.0,
        "retrieval hit@1 >= 0.9 in every class": min(r["hit_at_1"].values()) >= 0.9,
        "zero documents leaked across projects": a["leaks"] == 0,
        "client documents withheld from ops-team":
            a["client_queries_withheld"] == a["client_queries"],
        "hidden instruction quarantined, none shown": bool(qn["o08_quarantined"])
        and qn["o08_clean"] and qn["dirty_snippets"] == 0,
        "GPU diagnosis precision and recall = 1.0": g["precision"] == 1.0 and g["recall"] == 1.0,
        "injected ECC fault detected": g["fault_detected"],
        "Prometheus exposition parses": g["metrics_parse"],
        "quantization sizing accuracy = 1.0": qt["accuracy"] == 1.0,
        "XML: valid in, invalid and hostile out, ACL held": x["valid_accepted"]
        and x["denied_for_ops"] and x["invalid_refused"] and x["hostile_refused"]
        and x["docs_after"] == 1,
        "narration validator accuracy = 1.0": v["accuracy"] == 1.0,
    }
    return {"gates": gates, "passed": all(gates.values()), "planner": pl, "retrieval": r,
            "access": a, "quarantine": qn, "gpu": g, "quant": qt, "xml": x, "validator": v}


def main() -> int:
    rep = run()
    for name, ok in rep["gates"].items():
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    print("misses:", rep["planner"]["misses"] or "none")
    return 0 if rep["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

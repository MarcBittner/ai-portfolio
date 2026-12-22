"""One-off: write criteria from train rationales and label case facts, on a Claude subscription through `claude -p`.

Not part of the app or the image. Every prompt and raw answer is written to --evidence; the repository keeps the
answers, the case ids and a hash of each prompt (the prompts quote the dataset, which is not republished here).

  python tools/build_labels.py criteria|label --build BUILD_DIR --out data/dmhc --evidence DIR
"""
import argparse
import datetime
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from leeway import adapter, criteria  # noqa: E402

CRITERIA_MODEL, LABEL_MODEL = "claude-sonnet-5-6", "claude-haiku-5-5"
CRITERIA_SYSTEM = "You read written decisions by expert reviewers and name the factual tests they applied. Reply with JSON only."
CRITERIA_PROMPT = """Below are {n} independent review decisions about "{type}". Some approved the request, some did not.

List 6 to 10 yes/no questions about the PATIENT'S FACTS that these reviewers' decisions turn on.
Rules:
- Each question must be answerable from an intake record written before any review (history, measurements, prior treatment, current state). Never ask whether something is "medically necessary", "appropriate", "indicated", "supported" or "meets criteria".
- One fact per question. Say the threshold when the reviewers use one.
- For each, copy a short quote (under 100 characters) exactly, character for character, from one decision that shows the reviewer relying on it, and give that decision's number.

Reply as {{"criteria":[{{"key":"snake_case","question":"...?","quote":"...","case":3}}]}}

{cases}"""
LABEL_SYSTEM = "You answer factual questions about case descriptions, using only what the text says. Reply with JSON only."
LABEL_PROMPT = """Questions:
{questions}

For each case below answer every question in order with one letter: y (the text says yes), n (the text says no), u (the text does not say). Do not guess from what is usual.

Reply as {{"answers":{{"<case number>":"<{k} letters>"}}}} with all {m} cases.

{cases}"""

lock = threading.Lock()


def claude(model: str, system: str, prompt: str, effort: str) -> str:
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    with tempfile.TemporaryDirectory() as empty:
        p = subprocess.run(
            ["claude", "-p", "--model", model, "--system-prompt", system, "--tools", "", "--setting-sources", "",
             "--strict-mcp-config", "--no-session-persistence", "--effort", effort, "--output-format", "json"],
            input=prompt, capture_output=True, text=True, timeout=600, env=env, cwd=empty)
    if p.returncode:
        raise RuntimeError((p.stdout or p.stderr)[-300:])
    out = json.loads(p.stdout)
    if out.get("is_error"):
        raise RuntimeError(str(out.get("result"))[-300:])
    return out["result"]


def parse(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw, re.S)
    return json.loads(m.group(0))


def record(args, kind, ctype, model, system, prompt, raw, ids, ok):
    stamp = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
    sha = hashlib.sha256((system + "\n" + prompt).encode()).hexdigest()
    with lock:
        with (args.evidence / f"{kind}-calls.jsonl").open("a") as f:
            f.write(json.dumps({"at": stamp, "model": model, "type": ctype, "system": system, "prompt": prompt, "raw": raw, "ok": ok}) + "\n")
        if ok:
            with (args.out / f"{kind}_log.jsonl").open("a") as f:
                f.write(json.dumps({"at": stamp, "model": model, "type": ctype, "prompt_sha256": sha, "case_ids": ids, "raw": raw}) + "\n")


def make_criteria(args, cfg):
    train = adapter.read(args.build / "train.jsonl")
    result = {}

    def one(ctype):
        rng = random.Random(ctype)
        pool = [c for c in train if c["type"] == ctype]
        yes, no = [c for c in pool if c["approve"]], [c for c in pool if not c["approve"]]
        picked = rng.sample(no, min(30, len(no)))
        picked += rng.sample(yes, min(60 - len(picked), len(yes)))
        rng.shuffle(picked)
        cases = "\n\n".join(f"### {i + 1}\n{c['rationale'][:2600]}" for i, c in enumerate(picked))
        prompt = CRITERIA_PROMPT.format(n=len(picked), type=ctype, cases=cases)
        raw = claude(CRITERIA_MODEL, CRITERIA_SYSTEM, prompt, "medium")
        found = parse(raw)["criteria"]
        record(args, "criteria", ctype, CRITERIA_MODEL, CRITERIA_SYSTEM, prompt, raw, [c["id"] for c in picked], True)
        kept, dropped = criteria.verify(found, picked)
        print(ctype, "kept", len(kept), "dropped for an unfound quote", len(dropped))
        result[ctype] = {"criteria": kept, "dropped_unfound_quote": len(dropped), "read": len(picked)}

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, cfg["model_types"]))
    (args.out / "criteria.json").write_text(json.dumps({t: result[t] for t in cfg["model_types"]}, indent=1))


def label(args, cfg):
    crit = json.loads((args.out / "criteria.json").read_text())
    cases = adapter.read(args.build / "train.jsonl") + adapter.read(args.build / "test.jsonl")
    path = args.out / "labels.jsonl"
    done = {json.loads(line)["id"] for line in path.open()} if path.exists() else set()
    jobs = []
    for ctype, spec in crit.items():
        todo = [c for c in cases if c["type"] == ctype and c["has_facts"] and c["id"] not in done]
        random.Random(ctype).shuffle(todo)  # so a batch is never all one year or all one split
        jobs += [(ctype, spec["criteria"], todo[i:i + 20]) for i in range(0, len(todo), 20)]
    print(len(jobs), "calls,", len(done), "cases already labelled")

    def one(job):
        ctype, qs, batch = job
        k = len(qs)
        prompt = LABEL_PROMPT.format(
            questions="\n".join(f"{i + 1}. {q['question']}" for i, q in enumerate(qs)), k=k, m=len(batch),
            cases="\n\n".join(f"### {i + 1}\n{c['facts'][:1800]}" for i, c in enumerate(batch)))
        for _ in range(3):
            try:
                raw = claude(LABEL_MODEL, LABEL_SYSTEM, prompt, "low")
                ans = parse(raw)["answers"]
                good = {int(n) - 1: v.lower() for n, v in ans.items() if re.fullmatch(f"[ynuYNU]{{{k}}}", str(v))}
                ok = len(good) >= len(batch) - 1
            except (RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired) as ex:
                raw, good, ok = f"error: {ex}", {}, False
            record(args, "label", ctype, LABEL_MODEL, LABEL_SYSTEM, prompt, raw, [c["id"] for c in batch], ok)
            if ok:
                with lock, path.open("a") as f:
                    for i, c in enumerate(batch):
                        if i in good:
                            f.write(json.dumps({"id": c["id"], "f": criteria.facts_hash(c["facts"]), "v": good[i]}, separators=(",", ":")) + "\n")
                return True
        return False

    with ThreadPoolExecutor(4) as ex:
        results = list(ex.map(one, jobs))
    print("calls ok", sum(results), "of", len(results))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["criteria", "label"])
    ap.add_argument("--adapter", default="adapters/dmhc.yaml")
    ap.add_argument("--build", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--evidence", type=Path, required=True)
    args = ap.parse_args()
    args.evidence.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)
    {"criteria": make_criteria, "label": label}[args.step](args, adapter.load(args.adapter))

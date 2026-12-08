"""Plain-English job request to a validated job spec, Kubernetes Job and sbatch script.

The model only extracts fields. A number it returns must appear in the request, and policy
limits are applied by code.
"""

from __future__ import annotations

import json
import re

from .sim import GPUS_PER_NODE, TEAMS

MAX_GPUS = 64
MAX_HOURS = 72
SYSTEM = ('Extract a GPU job request as JSON only: {"gpus": int or null, "hours": number or null, '
          '"team": "research"|"inference"|"platform" or null, "urgent": true|false}. '
          "Use null when the request does not say. Never guess.")
WORDS = {"one": 1, "two": 2, "four": 4, "eight": 8, "sixteen": 16, "thirty-two": 32}


def _text_numbers(text: str) -> set[float]:
    low = text.lower()
    found = {float(n) for n in re.findall(r"\d+(?:\.\d+)?", low)}
    found |= {float(v) for w, v in WORDS.items() if re.search(rf"\b{w}\b", low)}
    if re.search(r"\b(a|one) day\b|\bovernight\b", low):
        found.add(24.0 if "day" in low else 12.0)
    found |= {n * 8 for n in list(found) if "node" in low}
    found |= {n * 24 for n in list(found) if "day" in low}
    return found


def rules_extract(text: str) -> dict:
    low = text.lower()
    for word, value in WORDS.items():
        low = re.sub(rf"\b{word}\b", str(value), low)
    gpus = hours = None
    if m := re.search(r"(\d+)\s*(?:x\s*)?(?:h100s?\s*)?(?:-\s*)?gpus?\b|(\d+)\s*x?\s*h100", low):
        gpus = int(m.group(1) or m.group(2))
    elif m := re.search(r"(\d+)\s*(?:full\s+)?nodes?\b", low):
        gpus = int(m.group(1)) * GPUS_PER_NODE
    if m := re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\b", low):
        hours = float(m.group(1))
    elif m := re.search(r"(\d+)\s*days?\b", low):
        hours = float(m.group(1)) * 24
    team = next((t for t in TEAMS if t in low), None)
    urgent = bool(re.search(r"\burgent|\basap|production is|\boutage\b", low))
    return {"gpus": gpus, "hours": hours, "team": team, "urgent": urgent}


def parse_model(reply: str, text: str) -> dict | None:
    """None means the reply is unusable: not JSON, wrong types, or a number the request never stated."""
    m = re.search(r"\{.*?\}", reply, re.S)
    if not m:
        return None
    try:
        raw = json.loads(m.group(0))
    except ValueError:
        return None
    stated = _text_numbers(text)
    spec = {"gpus": None, "hours": None, "team": None, "urgent": bool(raw.get("urgent"))}
    for key in ("gpus", "hours"):
        v = raw.get(key)
        if v is None:
            continue
        if isinstance(v, bool) or not isinstance(v, (int, float)) or float(v) not in stated:
            return None
        spec[key] = int(v) if key == "gpus" else float(v)
    if raw.get("team") in TEAMS and raw["team"] in text.lower():
        spec["team"] = raw["team"]
    return spec


def check(spec: dict) -> tuple[str, list[str]]:
    """Returns (decision, reasons): accepted, needs_info or refused."""
    missing = [k for k in ("gpus", "hours", "team") if not spec.get(k)]
    if missing:
        return "needs_info", [f"the request does not say: {', '.join(missing)}"]
    reasons = []
    g = spec["gpus"]
    if g < 1 or g > MAX_GPUS:
        reasons.append(f"{g} GPUs is outside the 1 to {MAX_GPUS} limit per job")
    elif g > GPUS_PER_NODE and g % GPUS_PER_NODE:
        reasons.append(f"multi-node jobs take whole nodes: ask for a multiple of {GPUS_PER_NODE}")
    if spec["hours"] > MAX_HOURS:
        reasons.append(f"{spec['hours']:g} hours is over the {MAX_HOURS} hour limit; split with checkpoints")
    return ("refused", reasons) if reasons else ("accepted", [])


def artifacts(spec: dict) -> dict:
    nodes = max(1, spec["gpus"] // GPUS_PER_NODE)
    per_node = spec["gpus"] if nodes == 1 else GPUS_PER_NODE
    name = f"{spec['team']}-train"
    prio = "urgent" if spec["urgent"] else "standard"
    k8s = f"""apiVersion: batch/v1
kind: Job
metadata:
  generateName: {name}-
  labels: {{team: {spec['team']}}}
spec:
  completions: {nodes}
  parallelism: {nodes}
  completionMode: Indexed
  activeDeadlineSeconds: {int(spec['hours'] * 3600)}
  template:
    spec:
      priorityClassName: {prio}
      restartPolicy: Never
      containers:
      - name: train
        image: registry.example/train:pinned
        resources:
          limits: {{nvidia.com/gpu: {per_node}}}
"""
    minutes = int(spec["hours"] * 60)
    slurm = f"""#!/bin/bash
#SBATCH --job-name={name}
#SBATCH --account={spec['team']}
#SBATCH --qos={prio}
#SBATCH --nodes={nodes}
#SBATCH --gres=gpu:{per_node}
#SBATCH --time={minutes // 60:02d}:{minutes % 60:02d}:00
#SBATCH --requeue
srun python train.py --resume-from-checkpoint auto
"""
    return {"kubernetes": k8s, "slurm": slurm}

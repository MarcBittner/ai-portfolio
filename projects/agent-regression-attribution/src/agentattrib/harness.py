"""One trial: a fresh sandbox folder, an agent loop over file-backed tools, and a grader that reads the answer file.

The model is a seeded stand-in, so results repeat exactly. Harness, tool and environment effects are real code paths.
"""

from __future__ import annotations

import hashlib
import json
import random
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from .tasks import Task

# slip: chance of an arithmetic slip per answer. checks_units: converts a unit the prompt did not mention.
MODELS = {
    "model-large": {"slip": 0.03, "checks_units": True, "usd_per_1k": 0.012},
    "model-small": {"slip": 0.22, "checks_units": False, "usd_per_1k": 0.002},
}

FACTORS = {
    "model": {"label": "Model", "options": list(MODELS)},
    "prompt": {"label": "Prompt", "options": ["states units", "short, no units"]},
    "tools": {"label": "Vault tool", "options": ["v1 (percent)", "v2 (basis points)"]},
    "paging": {"label": "Harness: long results", "options": ["reads every page", "first page only"]},
    "retry": {"label": "Harness: tool errors", "options": ["retry twice", "no retry"]},
    "verify": {"label": "Harness: self-check", "options": ["on", "off"]},
    "environment": {"label": "Environment", "options": ["quiet", "rate limited"]},
}

BASELINE = {
    "model": "model-large",
    "prompt": "states units",
    "tools": "v1 (percent)",
    "paging": "reads every page",
    "retry": "retry twice",
    "verify": "on",
    "environment": "quiet",
}

PAGE = 10


class ToolError(RuntimeError):
    pass


@dataclass
class Trial:
    task: str
    trial: int
    passed: bool
    answer: float | None
    expected: float
    failure: str
    tokens: int
    cost_usd: float
    tool_calls: int
    trace: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def _rng(*parts: object) -> random.Random:
    digest = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


class Sandbox:
    def __init__(self, root: Path, task: Task, config: dict, trial: int):
        self.root, self.config = root, config
        self.flaky = _rng("env", task.id, trial)
        (root / "vault.json").write_text(json.dumps(task.vault))
        (root / "positions.json").write_text(json.dumps(task.positions))

    def _gate(self) -> None:
        roll = self.flaky.random()
        if self.config["environment"] == "rate limited" and roll < 0.35:
            raise ToolError("429 rate limited")

    def vault_metrics(self) -> dict:
        self._gate()
        v = json.loads((self.root / "vault.json").read_text())
        util = v["borrowed_usd"] / v["supplied_usd"]
        if self.config["tools"].startswith("v2"):
            return {"utilisation": round(util * 10_000), "apy": round(v["apy_fraction"] * 10_000)}
        return {"utilisation": round(util * 100, 2), "apy": round(v["apy_fraction"] * 100, 2)}

    def positions(self, page: int) -> dict:
        self._gate()
        rows = json.loads((self.root / "positions.json").read_text())
        return {"rows": rows[page * PAGE : (page + 1) * PAGE], "more": (page + 1) * PAGE < len(rows)}

    def write_answer(self, value: float) -> None:
        (self.root / "answer.json").write_text(json.dumps({"value": value}))


def run_trial(task: Task, config: dict, trial: int) -> Trial:
    model = MODELS[config["model"]]
    # Seeded on task and trial only, so two configurations are compared on the same draw.
    slip_roll = _rng("slip", task.id, trial).random()
    trace: list[str] = []
    tokens = 420 if config["prompt"] == "states units" else 260
    calls = 0

    def call(label: str, fn):
        nonlocal tokens, calls
        attempts = 3 if config["retry"] == "retry twice" else 1
        for attempt in range(attempts):
            calls += 1
            try:
                out = fn()
            except ToolError as exc:
                tokens += 60
                trace.append(f"{label} -> error: {exc}")
                if attempt == attempts - 1:
                    raise
                continue
            body = json.dumps(out)
            tokens += len(body) // 4
            trace.append(f"{label} -> {body if len(body) <= 160 else body[:157] + '...'}")
            return out

    with tempfile.TemporaryDirectory(prefix="trial-") as tmp:
        box = Sandbox(Path(tmp), task, config, trial)
        answer: float | None = None
        cause = ""
        try:
            if task.kind == "exposure":
                page, total = 0, 0.0
                while True:
                    out = call(f"list_positions(page={page})", lambda p=page: box.positions(p))
                    total += sum(r["supplied_usd"] for r in out["rows"])
                    if not out["more"]:
                        break
                    if config["paging"] == "first page only":
                        trace.append("harness: further pages dropped")
                        cause = "missed rows"
                        break
                    page += 1
                answer = total
            else:
                key = "utilisation" if task.kind == "utilisation" else "apy"
                raw = call("vault_metrics()", box.vault_metrics)[key]
                answer = float(raw)
                if config["tools"].startswith("v2"):
                    if config["prompt"] == "states units" or model["checks_units"]:
                        answer = round(raw / 100, 2)
                        trace.append(f"agent: converted {raw} basis points to {answer} percent")
                    else:
                        cause = "wrong unit"
                        trace.append(f"agent: no unit stated, reported {raw} as it came")

            if slip_roll < model["slip"]:
                answer = round(answer * 1.07, 2)
                trace.append(f"agent: arithmetic slip, drafted {answer}")
                cause = cause or "arithmetic slip"
                if config["verify"] == "on" and _rng("catch", task.id, trial).random() < 0.8:
                    answer = round(answer / 1.07, 2)
                    cause = "" if cause == "arithmetic slip" else cause
                    trace.append(f"self-check: recomputed {answer}")
            if config["verify"] == "on":
                tokens += 180
            box.write_answer(answer)
            answer = json.loads((box.root / "answer.json").read_text())["value"]
        except ToolError:
            cause = "tool error"

    tolerance = 0.5 if task.unit == "usd" else 0.011
    passed = answer is not None and abs(answer - task.expected) <= tolerance
    trace.append(f"grader: expected {task.expected}, got {answer} -> {'pass' if passed else 'fail'}")
    return Trial(
        task.id, trial, passed, answer, task.expected, "" if passed else (cause or "wrong answer"),
        tokens, round(tokens / 1000 * model["usd_per_1k"], 6), calls, trace,
    )

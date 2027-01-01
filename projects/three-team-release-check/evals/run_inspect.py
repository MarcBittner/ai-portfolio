"""Scores the recorded answers of each version in Inspect, five epochs, and keeps the log files.

Usage: python evals/run_inspect.py   (needs the "evals" extra)
"""
import json
import re
import shutil
import zipfile
from pathlib import Path

from inspect_ai import Epochs, Task
from inspect_ai import eval as inspect_eval
from inspect_ai.dataset import Sample
from inspect_ai.log._samples import sample_active
from inspect_ai.model import ModelAPI, ModelOutput, get_model, modelapi
from inspect_ai.scorer import CORRECT, INCORRECT, Score, accuracy, scorer
from inspect_ai.solver import generate

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RUNS = 5
VERSIONS = {"claims": ["v1", "v2", "v3", "v4"], "letters": ["v1", "v2"], "parts": ["v1", "v2"]}


def recorded(name, run):
    text = (DATA / "recordings" / f"{name}-run{run}.txt").read_text()
    if "### L1" in text and not name.startswith("grade-"):
        return {k: v.strip() for k, v in re.findall(r"^### (L\d+)\s*\n(.*?)(?=^### |\Z)", text, re.MULTILINE | re.DOTALL)}
    return {k: v.strip() for k, v in re.findall(r"^([CPL]\d+):(.*)$", text, re.MULTILINE)}


class Playback(ModelAPI):
    """Gives back what a Claude model answered to this case in the run that matches the epoch."""

    async def generate(self, input, tools, tool_choice, config):
        active = sample_active()
        answer = recorded(self.model_name, active.epoch)[str(active.sample.id)]
        return ModelOutput.from_content(self.model_name, answer)


@modelapi(name="recorded")
def recorded_provider():
    return Playback


@scorer(metrics=[accuracy()])
def exact_word():
    async def score(state, target):
        answer = state.output.completion.strip()
        return Score(value=CORRECT if answer == target.text else INCORRECT, answer=answer)

    return score


@scorer(metrics={"facts": [accuracy()], "tone": [accuracy()]})
def model_grade(version):
    async def score(state, target):
        grader = get_model(f"recorded/grade-{version}")
        marks = (await grader.generate(f"Mark this letter.\n{state.input_text}\n{state.output.completion}")).completion
        found = dict(re.findall(r"(facts|tone)=(PASS|FAIL)", marks))
        value = {k: CORRECT if found.get(k) == "PASS" else INCORRECT for k in ("facts", "tone")}
        return Score(value=value, answer=state.output.completion, explanation=marks)

    return score


def task(client, version):
    cases = json.loads((DATA / "cases" / f"{client}.json").read_text())
    prompt = (DATA / "prompts" / f"{client}-{version}.md").read_text()
    name = f"{client}-{version}"
    return Task(
        dataset=[Sample(id=c["id"], input=c["input"], target=c["right"], metadata={"kind": c["kind"]}) for c in cases],
        solver=generate(),
        scorer=model_grade(name) if client == "letters" else exact_word(),
        epochs=Epochs(RUNS),
        name=name,
        metadata={"client": client, "version": version, "prompt": prompt},
    )


def repack(log):
    """Inspect packs with zstd, which Python 3.11 cannot open; plain deflate keeps the same members."""
    with zipfile.ZipFile(log) as packed:
        members = [(i.filename, packed.read(i.filename)) for i in packed.infolist()]
    with zipfile.ZipFile(log, "w", zipfile.ZIP_DEFLATED) as plain:
        for name, data in members:
            plain.writestr(name, data)


def main():
    out = DATA / "logs"
    shutil.rmtree(out, ignore_errors=True)
    for client, versions in VERSIONS.items():
        for version in versions:
            name = f"{client}-{version}"
            done = inspect_eval(task(client, version), model=f"recorded/{name}", log_dir=str(out / "raw"),
                                log_format="eval", display="none", score_display=False)[0]
            if done.status != "success":
                raise SystemExit(f"{name}: {done.status} {done.error}")
            log = Path(done.location.removeprefix("file://")).rename(out / f"{name}.eval")
            repack(log)
            print(name, done.status, flush=True)
    shutil.rmtree(out / "raw")


if __name__ == "__main__":
    main()

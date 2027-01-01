"""Scores every recorded version with Inspect and writes one log per version to logs/.

Run: python -m releasecheck.evaluate   (needs inspect_ai; the app itself only reads the logs)
"""
import gzip
import json
import re
import sys
from pathlib import Path

from inspect_ai import Epochs, Task, eval
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import (
    ChatCompletionChoice,
    ChatMessageAssistant,
    GenerateConfig,
    ModelAPI,
    ModelOutput,
    get_model,
    modelapi,
)
from inspect_ai.scorer import CORRECT, INCORRECT, Score, Target, accuracy, mean, scorer
from inspect_ai.solver import Generate, TaskState, solver

from .clients import CLIENTS
from .paths import DATA, LOGS
from .rule import RUNS


def recorded_answers(name: str, run: int) -> dict[str, str]:
    """One recording holds the answers to every case of one run."""
    text = (DATA / "recordings" / f"{name}-run{run}.txt").read_text()
    if name.startswith("letters"):
        return {i: body.strip() for i, body in re.findall(r"^### (L\d+)\s*\n(.*?)(?=^### |\Z)", text, re.MULTILINE | re.DOTALL)}
    return dict(re.findall(r"^\W*([CPL]\d+)\s*:\s*(.+?)\s*$", text, re.MULTILINE))


@modelapi(name="recorded")
def recorded():
    class Recorded(ModelAPI):
        """Plays back the recorded answers of a Claude model. It calls no model."""

        async def generate(self, input, tools, tool_choice, config):
            asked = config.extra_body
            answer = recorded_answers(self.model_name, asked["run"])[asked["case"]]
            choice = ChatCompletionChoice(message=ChatMessageAssistant(content=answer, model=self.model_name))
            return ModelOutput(model=self.model_name, choices=[choice])

    return Recorded


def _asked(state_or_id, run: int) -> GenerateConfig:
    return GenerateConfig(extra_body={"case": str(state_or_id), "run": run}, cache=False)


@solver
def recorded_solver():
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        state.output = await get_model().generate(state.messages, config=_asked(state.sample_id, state.epoch))
        return state

    return solve


@scorer(metrics=[accuracy()])
def exact_route():
    async def score(state: TaskState, target: Target) -> Score:
        given = state.output.completion.strip().upper()
        return Score(value=CORRECT if given == target.text else INCORRECT, answer=given)

    return score


@scorer(metrics=[accuracy()])
def exact_part():
    async def score(state: TaskState, target: Target) -> Score:
        given = state.output.completion.strip().upper()
        return Score(value=CORRECT if given == target.text else INCORRECT, answer=given)

    return score


@scorer(metrics={"*": [mean()]})
def graded_letter(version: str):
    async def score(state: TaskState, target: Target) -> Score:
        grader = get_model(f"recorded/grade-{version}")
        reply = await grader.generate(state.output.completion, config=_asked(state.sample_id, state.epoch))
        marks = dict(re.findall(r"(facts|tone)=(PASS|FAIL)", reply.completion))
        return Score(value={k: int(v == "PASS") for k, v in marks.items()}, answer=state.output.completion)

    return score


def task(client_key: str, version: str) -> Task:
    cases = json.loads((DATA / "cases" / f"{client_key}.json").read_text())
    samples = [Sample(id=c["id"], input=c["input"], target=c["right"], metadata={"kind": c["kind"]}) for c in cases]
    scorers = {"claims": exact_route, "parts": exact_part}
    chosen = graded_letter(version) if client_key == "letters" else scorers[client_key]()
    return Task(dataset=MemoryDataset(samples, name=f"{client_key}-cases"), solver=recorded_solver(),
                scorer=chosen, epochs=Epochs(RUNS), name=version)


def run(log_dir: Path = LOGS) -> None:
    log_dir.mkdir(exist_ok=True)
    for client in CLIENTS:
        for version in client.versions:
            [log] = eval(task(client.key, version), model=f"recorded/{version}", log_dir=str(log_dir),
                         log_format="json", display="none", log_model_api=False)
            if log.status != "success":
                sys.exit(f"{version}: {log.error}")
            written = Path(log.location.removeprefix("file://"))
            # An Inspect JSON log, gzipped: `gunzip` gives the file that `inspect view` reads.
            (log_dir / f"{version}.json.gz").write_bytes(gzip.compress(written.read_bytes(), mtime=0))
            written.unlink()


if __name__ == "__main__":
    run()

"""Decide which earlier version can safely go back in.

It reads the registry, each version's small stored set, the Terraform image rule and the list of feed
changes. It does not see the full year of discharges or what the versions scored on it.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn

from . import features, world
from .registry import NAME, connect, file_fingerprint, model_dir, model_file

import mlflow  # isort: skip  (registry sets the environment first)

TERRAFORM = next(
    p for p in (Path(__file__).resolve().parents[2] / "terraform" / "serving.tf", Path("terraform/serving.tf").resolve())
    if p.exists()
)

# Why a replay differs, in plain words. {since} is the month the feed changed.
CAUSES = {
    "creatinine_umol": "It expects creatinine (a kidney blood value) in mg/dL; since {since} hospitals B and C "
    "send micromol/L.",
    "albumin_zero": "It reads a missing albumin (a blood protein), now sent as 0, as a real value of 0.",
    "column_order": "It reads columns by their position, and the feed now sends them in another order.",
    "codes_swapped": "It reads the old list of discharge destinations: two codes have swapped places.",
    "stay_renamed": "It asks for the column for days in hospital by its old name.",
    "bnp_text": "It drops a very high heart-strain result that now arrives as the text >5000.",
    "albumin_grams_litre": "It expects albumin (a blood protein) in g/dL; since {since} the feed sends g/L.",
    "own_code": "Today's feature code puts patients in other age groups than the code this model learned with.",
    "own_image": "It differs in today's image and matches in the image of its release.",
}
INPUT_NAMES = {"weekend": "weekend discharge", "hemoglobin_low": "low hemoglobin"}


def keep_count(terraform: Path = TERRAFORM) -> int:
    text = terraform.read_text()
    if not re.search(r'countType\s*=\s*"imageCountMoreThan"', text):
        raise ValueError("the image rule is not a keep-the-last-N rule")
    return int(re.search(r"countNumber\s*=\s*(\d+)", text).group(1))


def images_left(date: str, terraform: Path = TERRAFORM) -> set[str]:
    """Tags still in the repository: the newest N pushes, as the lifecycle rule leaves them."""
    pushed = sorted((d, tag) for d, tag in world.IMAGE_PUSHES if d <= date)
    return {tag for _, tag in pushed[-keep_count(terraform):]}


def _hash(value: object) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def _pretty(date: str) -> str:
    return pd.Timestamp(date).strftime("%-d %B %Y")


class Registry:
    def __init__(self, workdir: Path):
        self.workdir = Path(workdir)
        self.client = connect(self.workdir)
        self._models: dict[Path, tuple] = {}
        self._stored: dict[int, tuple[pd.DataFrame, np.ndarray]] = {}
        self._meta: dict[int, dict] = {}

    def tags(self, version: int) -> dict:
        if version not in self._meta:
            self._meta[version] = dict(self.client.get_model_version(NAME, str(version)).tags)
        return self._meta[version]

    def stored(self, version: int) -> tuple[pd.DataFrame, np.ndarray]:
        if version not in self._stored:
            run = self.tags(version)["stored_examples_run"]
            path = mlflow.artifacts.download_artifacts(run_id=run, artifact_path="stored_examples.json")
            data = json.loads(Path(path).read_text())
            records = pd.DataFrame(data["records"])
            records = records.astype({"albumin": float, "bnp": float})
            self._stored[version] = (records, np.array(data["risk"]))
        return self._stored[version]

    def load(self, path: Path) -> tuple:
        """The real pyfunc load, with whatever it warned about."""
        if path not in self._models:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                model = mlflow.pyfunc.load_model(str(path))
            notes = [str(w.message) for w in caught if type(w.message).__name__ == "InconsistentVersionWarning"]
            self._models[path] = (model, notes)
        return self._models[path]


def _score(model, release: str, table: pd.DataFrame, image: dict) -> tuple[np.ndarray | None, str]:
    try:
        inputs = features.build(release, table, image)
        return model.predict(inputs)[:, 1], ""
    except KeyError as error:
        return None, f"the feature code asks for a column {error} that the feed does not send"
    except mlflow.exceptions.MlflowException as error:
        names = [c.name for c in model.metadata.get_input_schema().inputs]
        missing = [n for n in names if n not in inputs.columns]
        if missing:
            names = ", ".join(f"“{INPUT_NAMES.get(n, n)}”" for n in missing)
            return None, f"MLflow: today's feature code no longer makes the input {names}"
        return None, f"MLflow: {str(error).splitlines()[0][:160]}"


def _explain(model, way, version, night, records, risks, release, image) -> list[str]:
    """Undo one difference at a time, then two and more, until the stored risks come out again."""
    date = world.NIGHTS[night]["date"]
    now = world.changes_on(date)
    own_release, own_image, then = world.original_pieces(version, image["sklearn"])
    options = sorted(now - then, key=list(CAUSES).index)
    if way == "model" and release != own_release:
        options.append("own_code")
    if way != "model_code_image" and image["codes"] != own_image["codes"]:
        options.append("own_image")
    for size in range(1, len(options) + 1):
        for undone in itertools.combinations(options, size):
            got, _ = _score(
                model,
                own_release if "own_code" in undone else release,
                world.feed(records, now - set(undone)),
                own_image if "own_image" in undone else image,
            )
            if got is not None and np.all(np.abs(got - risks) <= world.TOLERANCE):
                # With the old feature code back, a change only that code trips over is not a cause.
                return ["own_code"] if "own_code" in undone else list(undone)
    return []


def check(reg: Registry, night: str, way: str, version: int, stored=None, explain: bool = True,
          terraform: Path = TERRAFORM) -> dict:
    """Every check for one version. All that can run do run, so the record is whole."""
    date = world.NIGHTS[night]["date"]
    tags = reg.tags(version)
    checks: dict[str, dict] = {}

    def record(key: str, name: str, result: str, detail: str, evidence: object = None) -> None:
        print_of = evidence if isinstance(evidence, str) and evidence.startswith("sha256:") else _hash(evidence)
        checks[key] = {"id": key, "name": name, "result": result, "detail": detail,
                       "fingerprint": "" if result == "skipped" else print_of}

    bad_since = world.NIGHTS[night]["marked_bad"].get(version)
    record("incident", "Not marked bad in an earlier incident", "fail" if bad_since else "pass",
           f"marked bad on {_pretty(bad_since)}" if bad_since else "no mark", [version, bad_since])
    in_date = tags["approval_until"] >= date
    record("approval", "Approval still in date", "pass" if in_date else "fail",
           f"approved by {tags['approved_by']} on {_pretty(tags['approved_on'])}, "
           f"valid until {_pretty(tags['approval_until'])}",
           [tags["approved_by"], tags["approved_on"], tags["approval_until"]])

    release, image = world.pieces(way, version, night, sklearn.__version__)
    gone = way == "model_code_image" and tags["image"] not in images_left(date, terraform)
    if way == "model_code_image":
        record("image", "Image still in the repository", "fail" if gone else "pass",
               f"{tags['image']} was removed by the keep-the-last-{keep_count(terraform)} rule" if gone
               else f"{tags['image']} is among the last {keep_count(terraform)} pushed", image["digest"])
    else:
        record("image", "Image still in the repository", "skipped", "the image does not go back")

    folder = model_dir(reg.workdir, night, version)
    actual = file_fingerprint(model_file(folder))
    same = actual == tags["model_sha256"]
    record("fingerprint", "Model file matches the registry", "pass" if same else "fail",
           "same fingerprint" if same else f"registry holds {tags['model_sha256'][:19]}, storage {actual[:19]}", actual)

    loads, mismatches, hospitals, causes, error = False, None, [], [], ""
    records, risks = stored if stored is not None else reg.stored(version)
    if gone:
        record("library", "Library the file was saved with", "skipped", "nothing to load it in")
        record("loads", "MLflow loads it and accepts the inputs", "skipped", "the image is gone")
        record("replay", "Stored risks come out the same", "skipped", "the image is gone")
    else:
        model, notes = reg.load(folder)
        record("library", "Library the file was saved with", "note" if notes else "pass",
               f"saved with scikit-learn {tags['library']}, loaded with {sklearn.__version__}: warning only, "
               "the stored risks decide" if notes else f"saved with scikit-learn {tags['library']}, no warning",
               [tags["library"], notes[:1]])
        got, error = _score(model, release, world.feed(records, world.changes_on(date)), image)
        loads = got is not None
        record("loads", "MLflow loads it and accepts the inputs", "pass" if loads else "fail",
               f"feature code release {release}" if loads else error, features.fingerprint(release))
        if loads:
            differs = np.abs(got - risks) > world.TOLERANCE
            mismatches = int(differs.sum())
            hospitals = sorted(records.hospital[differs].unique().tolist())
            largest = float(np.abs(got - risks).max())
            record("replay", "Stored risks come out the same", "fail" if mismatches else "pass",
                   f"{len(risks) - mismatches} of {len(risks)} the same within {world.TOLERANCE:g}; "
                   f"largest difference {largest:.2g}",
                   [records.patient.tolist(), np.round(got, 9).tolist()])
        else:
            record("replay", "Stored risks come out the same", "skipped", "it did not score")
        if explain and (not loads or mismatches):
            causes = _explain(model, way, version, night, records, risks, release, image)

    stop = next((k for k in ("incident", "approval", "image", "fingerprint", "loads", "replay")
                 if checks[k]["result"] == "fail"), None)
    if not loads:
        causes = sorted(causes, key=lambda c: c != "stay_renamed")  # what stops it from running comes first
    said = " ".join(
        CAUSES[c].format(since=pd.Timestamp(world.CHANGES.get(c, ("2026-01-01",))[0]).strftime("%B %Y"))
        for c in causes[:2]
    )
    reason = {
        None: "",
        "incident": f"It was marked bad after an incident on {_pretty(bad_since)}." if bad_since else "",
        "approval": f"Its approval ran out on {_pretty(tags['approval_until'])}.",
        "image": f"Its image is gone: the rule keeps only the last {keep_count(terraform)}.",
        "fingerprint": "The stored model file is not the one that was registered.",
        "loads": f"MLflow refuses it: {error.removeprefix('MLflow: ')}." if error.startswith("MLflow")
        else said or error + ".",
        "replay": said or "Its stored risks do not come out again, and no single known change explains it.",
    }[stop]
    return {
        "version": version,
        "released": tags["released"],
        "passed": stop is None,
        "stop": stop,
        "reason": reason,
        "loads": loads,
        "mismatches": mismatches,
        "examples": len(risks),
        "hospitals": hospitals,
        "causes": causes,
        "approved_by": tags["approved_by"],
        "approved_on": tags["approved_on"],
        "feature_code": release,
        "image": tags["image"] if way == "model_code_image" else "today's image",
        "image_digest": image["digest"],
        "checks": list(checks.values()),
    }


def find(reg: Registry, night: str, way: str) -> dict:
    """Newest first; stop at the first version that passes. None passing means none, not the least bad."""
    looked = []
    for version in range(world.LIVE - 1, 0, -1):
        looked.append(check(reg, night, way, version))
        if looked[-1]["passed"]:
            return {"chosen": version, "looked": looked}
    return {"chosen": None, "looked": looked}

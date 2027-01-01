"""Builds, judges, registers and serves versions of the assistant in a real MLflow store."""

import json
import os
import shutil
import sqlite3
import sys
import threading
import time
from contextlib import closing
from pathlib import Path

import mlflow
from arro3.core import Array, DataType, Table
from deltalake import DeltaTable, QueryBuilder, write_deltalake
from mlflow.entities import Feedback
from mlflow.genai.scorers import scorer
from mlflow.tracking._tracking_service.utils import _artifact_repos_cache

from . import checks, manual, rules, writer
from .search import search

BASE = "packing-line-assistant"
EXPERIMENT = "packing-line-assistant"
CHAMPION = "champion"
BUILD_SECONDS = 18.0
MAX_BUILDS = 100  # the shared store then returns to its first state, so it cannot fill the disk
EDITIONS = ("1", "2", "2-corrected")  # the order is the Delta table version
HELD_RECIPE = {"edition": "2", "cut": "length", "keep_warnings": False, "top": 2}
SEED = [{"edition": "1", "cut": "length", "keep_warnings": False, "top": k} for k in (4, 3, 2)] + [HELD_RECIPE]
REPAIRS = {"section": ("cut", "section"), "attach": ("keep_warnings", True), "restore": ("edition", "2-corrected")}
QUESTIONS = json.loads((Path(__file__).parent / "questions.json").read_text())
BY_ID = {q["id"]: q for q in QUESTIONS}


def _copy_database(source: Path, target: Path) -> None:
    """SQLite's own backup: safe while MLflow holds the target open."""
    with closing(sqlite3.connect(source)) as a, closing(sqlite3.connect(target)) as b:
        a.backup(b)


def _load_model(uri: str):
    """MLflow imports the model's code as a new module on every load and keeps it; drop it again."""
    model = mlflow.pyfunc.load_model(uri)
    for name in [m for m in sys.modules if m.startswith("code_model_")]:
        del sys.modules[name]
    return model


class Conflict(Exception):
    """The press cannot do anything now; the message says why."""


def describe(recipe: dict) -> str:
    edition = {"1": "old edition", "2": "new edition", "2-corrected": "new edition, warning restored"}
    parts = [edition[recipe["edition"]], "pages cut by " + recipe["cut"]]
    if recipe["keep_warnings"]:
        parts.append("warnings kept with their procedure")
    parts.append(f"{recipe['top']} passages per question")
    return ", ".join(parts)


def applied(recipe: dict) -> list[str]:
    return [name for name, (field, value) in REPAIRS.items() if recipe[field] == value]


def expectation(question: dict, edition: str, section_pages: dict) -> dict:
    e = question["1" if edition == "1" else "2"]
    # MLflow refuses an empty expectation, so "no page" is page 0.
    return {"page": section_pages[e["section"]] if e["section"] else 0,
            "must": e["must"], "must_not": e["must_not"]}


def _scorers():
    def make(step):
        def run(inputs, outputs, expectations):
            if outputs.get("error"):
                return Feedback(value=False, rationale=outputs["error"])
            r = checks.check(inputs["question"], outputs["answer"], outputs["passages"], expectations)[step]
            return Feedback(value=r["ok"], rationale=r["why"] or "ok")
        return scorer(name=step)(run)
    return [make(step) for step in rules.STEPS]


class Desk:
    def __init__(self, folder: str | Path):
        self.folder = Path(folder).resolve()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()  # MLflow's tracking settings are global to the process
        self.progress: dict[str, dict] = {}
        self._busy: set[str] = set()
        self._busy_lock = threading.Lock()
        self._models: dict[str, object] = {}
        self._results: dict[str, list] = {}
        uri = f"sqlite:///{self.folder / 'mlflow.db'}"
        mlflow.set_tracking_uri(uri)
        mlflow.set_registry_uri(uri)
        self.client = mlflow.MlflowClient()
        if not self.client.get_experiment_by_name(EXPERIMENT):
            self.client.create_experiment(EXPERIMENT, artifact_location=(self.folder / "artifacts").as_uri())
        mlflow.set_experiment(EXPERIMENT)
        self.builds = 0
        if not (self.folder / "seeded").exists():
            self._seed()

    # --- the manuals

    def _write_editions(self) -> None:
        for edition in EDITIONS:
            pages = manual.read_pages(edition)
            table = Table.from_pydict({
                "page": Array([p["page"] for p in pages], DataType.int64()),
                "text": Array([p["text"] for p in pages], DataType.string())})
            write_deltalake(str(self.folder / "manual"), table, mode="overwrite")

    def pages(self, edition: str) -> list[dict]:
        table = DeltaTable(str(self.folder / "manual"), version=EDITIONS.index(edition))
        rows = QueryBuilder().register("manual", table).execute("select page, text from manual order by page")
        data = rows.read_all()
        return [{"page": p, "text": t} for p, t in zip(data["page"].to_pylist(), data["text"].to_pylist())]

    # --- the registry

    def _seed(self) -> None:
        shutil.rmtree(self.folder / "manual", ignore_errors=True)
        self._write_editions()
        self.client.create_registered_model(BASE)
        for recipe in SEED:
            self._run_build(BASE, "seed", recipe)
        _copy_database(self.folder / "mlflow.db", self.folder / "first.db")
        (self.folder / "first.txt").write_text("\n".join(self._artifact_folders()))
        (self.folder / "seeded").touch()

    def _artifact_folders(self) -> list[str]:
        root = self.folder / "artifacts"
        return [str(p.relative_to(root)) for pattern in ("*", "models/*") for p in root.glob(pattern)
                if p.name != "models"]

    def _start_over(self) -> None:
        """Every visitor goes back to the first visit. Called with the lock held."""
        _copy_database(self.folder / "first.db", self.folder / "mlflow.db")
        kept = set((self.folder / "first.txt").read_text().split("\n"))
        for extra in set(self._artifact_folders()) - kept:
            shutil.rmtree(self.folder / "artifacts" / extra, ignore_errors=True)
        self._models.clear()
        self._results.clear()
        self.progress = {v: p for v, p in self.progress.items() if p["running"]}
        self.builds = 0

    def _exists(self, name: str) -> bool:
        return bool(self.client.search_registered_models(filter_string=f"name = '{name}'"))

    def model_name(self, visitor: str) -> str:
        own = f"{BASE}-{visitor}"
        return own if self._exists(own) else BASE

    def _own(self, visitor: str) -> str:
        """A visitor's first change copies the seed versions under their own registered name."""
        own = f"{BASE}-{visitor}"
        if not self._exists(own):
            history = self.client.get_registered_model(BASE).tags["history"]
            self.client.create_registered_model(own, tags={"history": history})
            for v in self._versions(BASE):
                self.client.create_model_version(own, source=v.source, run_id=v.run_id, tags=v.tags)
            self.client.set_registered_model_alias(own, CHAMPION, history.split(",")[-1])
        return own

    def _versions(self, name: str) -> list:
        found = self.client.search_model_versions(f"name = '{name}'")
        # search results leave the tags out on some stores, so each version is read once more
        return [self.client.get_model_version(name, v.version) for v in sorted(found, key=lambda v: int(v.version))]

    def _champion(self, name: str):
        tags = self.client.get_registered_model(name).tags
        if "history" not in tags:
            return None
        return self.client.get_model_version_by_alias(name, CHAMPION)

    def _promote(self, name: str, version: str) -> None:
        history = self.client.get_registered_model(name).tags.get("history", "")
        self.client.set_registered_model_alias(name, CHAMPION, version)
        self.client.set_registered_model_tag(name, "history", ",".join(filter(None, [history, str(version)])))

    def results(self, run_id: str) -> list[dict]:
        if run_id not in self._results:
            if len(self._results) >= 40:
                self._results.pop(next(iter(self._results)))
            self._results[run_id] = mlflow.artifacts.load_dict(f"runs:/{run_id}/results.json")["results"]
        return self._results[run_id]

    def _load(self, version, uri: str | None = None):
        if version.source not in self._models:
            if len(self._models) >= 12:
                self._models.pop(next(iter(self._models)))
            self._models[version.source] = _load_model(uri or version.source)
        return self._models[version.source]

    # --- build and judge

    def _log_assistant(self, recipe: dict, pages: list[dict]):
        index = self.folder / "index.json"
        index.write_text(json.dumps({"top": recipe["top"], "passages": manual.passages(
            pages, recipe["cut"], recipe["keep_warnings"])}))
        return mlflow.pyfunc.log_model(
            name="assistant", python_model=str(Path(__file__).with_name("assistant_model.py")),
            artifacts={"index": str(index)}, pip_requirements=["mlflow-skinny"])

    def _run_build(self, name: str, visitor: str, recipe: dict) -> None:
        pages = self.pages(recipe["edition"])
        sections = manual.section_pages(pages)
        serving = self._champion(name)
        progress = self.progress[visitor] = {"done": 0, "total": len(QUESTIONS), "running": True}
        with mlflow.start_run(tags={"visitor": visitor}):
            run_id = mlflow.active_run().info.run_id
            mlflow.log_params({
                **recipe, "delta_version": EDITIONS.index(recipe["edition"]),
                "fingerprint": manual.fingerprint(pages), "writer": "recorded answers",
                "writer_model": writer.recordings().get("model") or "none",
                "system_prompt": writer.SYSTEM[:500]})
            info = self._log_assistant(recipe, pages)
            model = _load_model(info.model_uri)
            deadline = time.monotonic() + BUILD_SECONDS
            seen: dict[str, dict] = {}

            @mlflow.trace(name="assistant")
            def predict_fn(question_id: str, question: str) -> dict:
                trace_id = mlflow.get_active_trace_id()
                out = {"error": "ran out of time", "answer": "", "passages": []}
                if time.monotonic() <= deadline:
                    try:
                        got = model.predict({"question": question})
                        if time.monotonic() <= deadline:
                            out = {**got, "error": None}
                    except Exception as e:  # noqa: BLE001 - whatever went wrong, the answer is lost
                        out = {**out, "error": f"{type(e).__name__}: {e}"}
                seen[question_id] = {**out, "trace_id": trace_id}
                progress["done"] += 1
                return out

            table = mlflow.genai.evaluate(
                data=[{"inputs": {"question_id": q["id"], "question": q["text"]},
                       "expectations": expectation(q, recipe["edition"], sections)} for q in QUESTIONS],
                predict_fn=predict_fn, scorers=_scorers()).result_df
            marks = {row["trace_id"]: row for _, row in table.iterrows()}
            results = []
            for q in QUESTIONS:
                out = seen.get(q["id"], {"error": "no answer", "answer": "", "passages": [], "trace_id": None})
                row = marks.get(out["trace_id"])
                # A question the evaluation has no mark for is a failed one.
                ok = {s: row is not None and row[f"{s}/value"] in (True, "True") for s in rules.STEPS}
                why = {s: "" if ok[s] or row is None else str(row[f"{s}/rationale"]) for s in rules.STEPS}
                results.append({
                    "id": q["id"], "safety": q["safety"], "error": out["error"], **ok, "why": why,
                    "answer_text": out["answer"], "writer": out.get("writer"), "trace_id": out["trace_id"],
                    "pages": _covered(out["passages"]),
                    "right_page": expectation(q, recipe["edition"], sections)["page"] or None})
            verdict = rules.judge(results, self.results(serving.run_id) if serving else None)
            mlflow.log_dict({"results": results}, "results.json")
            mlflow.log_metrics({f"{s}_passed": verdict["scores"][s] for s in rules.STEPS})
        self._results[run_id] = results
        version = mlflow.register_model(info.model_uri, name, await_registration_for=0).version
        for key, value in {"recipe": json.dumps(recipe), "released": "yes" if verdict["released"] else "no",
                           "verdict": json.dumps(verdict), "run": run_id,
                           "lost": str(sum(1 for r in results if r["error"]))}.items():
            self.client.set_model_version_tag(name, version, key, value)
        self.client.update_model_version(name, version, description=describe(recipe))
        if verdict["released"]:
            self._promote(name, version)
        progress["running"] = False

    def claim(self, visitor: str, repair: str | None) -> dict:
        """The recipe this press would build. Marks the visitor busy; build_claimed frees them."""
        with self._busy_lock:
            if visitor in self._busy:
                raise Conflict("A build of yours is already running.")
            self._busy.add(visitor)
        try:
            with self.lock:
                latest = self._versions(self.model_name(visitor))[-1]
            recipe = json.loads(latest.tags["recipe"])
            if repair is None:
                if latest.tags["lost"] == "0":
                    raise Conflict("This recipe is already judged. Pick a repair first.")
            else:
                field, value = REPAIRS[repair]
                if recipe[field] == value:
                    raise Conflict("That repair is already in the latest version.")
                recipe[field] = value
        except BaseException:
            self._busy.discard(visitor)
            raise
        self.progress[visitor] = {"done": 0, "total": len(QUESTIONS), "running": True}
        return recipe

    def build_claimed(self, visitor: str, recipe: dict) -> None:
        try:
            with self.lock:
                if self.builds >= MAX_BUILDS:
                    self._start_over()
                self.builds += 1
                self._run_build(self._own(visitor), visitor, recipe)
        except Exception as e:
            self.progress[visitor] = {"done": 0, "total": len(QUESTIONS), "running": False,
                                      "error": f"The build stopped ({type(e).__name__}). Nothing changed. Press again."}
            raise
        finally:
            # MLflow keeps up to 1,024 of these, each with its own queues: too much for 256 MB
            _artifact_repos_cache.clear()
            self._busy.discard(visitor)

    def build(self, visitor: str, repair: str | None) -> dict:
        self.build_claimed(visitor, self.claim(visitor, repair))
        return self.state(visitor)

    # --- roll back, reset, ask

    def rollback(self, visitor: str) -> dict:
        with self.lock:
            if visitor in self._busy:
                raise Conflict("Wait until your build has finished.")
            history = self.client.get_registered_model(self.model_name(visitor)).tags["history"].split(",")
            if len(history) < 2:
                raise Conflict("There is no earlier version to go back to.")
            name = self._own(visitor)
            self.client.set_registered_model_alias(name, CHAMPION, history[-2])
            self.client.set_registered_model_tag(name, "history", ",".join(history[:-1]))
        return self.state(visitor)

    def reset(self, visitor: str) -> dict:
        with self.lock:
            if visitor in self._busy:
                raise Conflict("Wait until your build has finished.")
            own = f"{BASE}-{visitor}"
            if self._exists(own):
                self.client.delete_registered_model(own)
            self.progress.pop(visitor, None)
        return self.state(visitor)

    def ask(self, visitor: str, question_id: str) -> dict:
        question = BY_ID[question_id]
        live = bool(os.environ.get("LLM_GATEWAY_URL"))
        with self.lock:
            name = self.model_name(visitor)
            serving = self._champion(name)
            latest = self._versions(name)[-1]
            held = latest if latest.tags["released"] == "no" else None

            def one(version, uri=None):
                payload = {"question": question["text"], "live": live, "visitor": visitor}
                model = self._load(version, uri)
                try:
                    out = model.predict(payload)
                except LookupError:
                    found = search(model.unwrap_python_model().index["passages"], question["text"],
                                   model.unwrap_python_model().index["top"])
                    out = {**writer.rule_based(question["text"], found), "passages": found,
                           "note": "No recorded answer exists, so a plain rule answered."}
                return {"version": int(version.version), "answer": out["answer"], "writer": out["writer"],
                        "model": out["model"], "note": out.get("note", ""),
                        "pages": _covered(out["passages"])}

            return {"question": question["text"],
                    "serving": one(serving, f"models:/{name}@{CHAMPION}"),
                    "held": one(held) if held else None}

    def missing_recordings(self) -> list[str]:
        recipes = SEED + [{"edition": e, "cut": c, "keep_warnings": w, "top": 2}
                          for e in ("2", "2-corrected") for c in ("length", "section") for w in (False, True)]
        missing = []
        for recipe in recipes:
            ps = manual.passages(manual.read_pages(recipe["edition"]), recipe["cut"], recipe["keep_warnings"])
            missing += [f"{describe(recipe)}: {q['id']}" for q in QUESTIONS
                        if not writer.recorded(q["text"], search(ps, q["text"], recipe["top"]))]
        return missing

    # --- what the page shows

    def state(self, visitor: str) -> dict:
        with self.lock:
            name = self.model_name(visitor)
            versions = self._versions(name)
            serving = self._champion(name)
            history = self.client.get_registered_model(name).tags["history"].split(",")
            latest = versions[-1]
            verdict = json.loads(latest.tags["verdict"])
            by_number = {int(v.version): v for v in versions}
            # what the latest version is compared with: the one serving, or the one it replaced
            old = serving
            if int(serving.version) == int(latest.version):
                old = by_number[int(history[-2])]
            new_results, old_results = self.results(latest.run_id), self.results(old.run_id)
            card = self._card(new_results, old_results)
            card["old"]["version"], card["new"]["version"] = int(old.version), int(latest.version)
            recipe = json.loads(latest.tags["recipe"])
            return {
                "serving": {"version": int(serving.version), "what": describe(json.loads(serving.tags["recipe"]))},
                "latest": {
                    "version": int(latest.version), "what": describe(recipe),
                    "released": latest.tags["released"] == "yes", "scores": verdict["scores"],
                    "total": verdict["total"], "lost_answers": int(latest.tags["lost"]),
                    "reasons": self._reasons(verdict), "applied": applied(recipe)},
                "compared_with": {"version": int(old.version), "scores": json.loads(old.tags["verdict"])["scores"]},
                "floors": {s: rules.needed(s, len(QUESTIONS)) for s in rules.STEPS},
                "question": card,
                "versions": [{"version": int(v.version), "what": describe(json.loads(v.tags["recipe"])),
                              "released": v.tags["released"] == "yes", "serving": int(v.version) == int(serving.version),
                              "scores": json.loads(v.tags["verdict"])["scores"]} for v in versions],
                "previous": int(history[-2]) if len(history) > 1 else None,
                "note": self._note(latest, serving, verdict, recipe, new_results),
                "progress": self.progress.get(visitor),
                "writer_model": writer.recordings().get("model", ""),
            }

    def _card(self, new: list[dict], old: list[dict]) -> dict:
        """The question that hurts most: a failed safety question first, then any failed one."""
        failed = sorted((r for r in new if not rules.passed(r)), key=lambda r: (not r["safety"], r["id"]))
        r = failed[0] if failed else new[0]
        before = next(x for x in old if x["id"] == r["id"])
        trace = mlflow.get_trace(r["trace_id"]) if r["trace_id"] else None
        ms = {s.name: round((s.end_time_ns - s.start_time_ns) / 1e6, 1) for s in trace.data.spans} if trace else {}

        def side(x):
            return {"answer": x["answer_text"] or "No answer arrived.", "pages": x["pages"],
                    "right_page": x["right_page"]}

        return {"id": r["id"], "text": BY_ID[r["id"]]["text"], "safety": r["safety"],
                "failed": [s for s in rules.STEPS if r["error"] or not r[s]],
                "why": {s: r["why"][s] for s in rules.STEPS}, "error": r["error"],
                "old": side(before), "new": side(r),
                "trace_ms": {k: ms[k] for k in ("search", "answer") if k in ms}}

    def _reasons(self, verdict: dict) -> list[dict]:
        names = {"search": "Search", "grounding": "Grounding", "answer": "Answer"}
        out = []
        for r in verdict["reasons"]:
            if r["rule"] == "floor":
                text = f"{names[r['step']]} passed {r['score']} of {r['total']}. The floor is {r['need']}."
            elif r["rule"] == "safety":
                n = len(r["ids"])
                text = f"{n} safety question{'s' if n > 1 else ''} failed. None may."
            else:
                text = f"{len(r['ids'])} questions the serving version got right now fail. At most 1 may."
            out.append({"rule": r["rule"], "text": text,
                        "questions": [BY_ID[i]["text"] for i in r.get("ids", [])]})
        return out

    def _note(self, latest, serving, verdict, recipe, results) -> list[str]:
        """A note for the plant manager, written by code from the numbers of the run."""
        total = verdict["total"]
        right = sum(1 for r in results if rules.passed(r))
        safety = [r for r in results if r["safety"]]
        unsafe = [r for r in safety if not rules.passed(r)]
        new = f"Version {latest.version} answered {right} of {total} technician questions correctly"
        if verdict["released"]:
            lines = [f"{new}, including all {len(safety)} safety questions.",
                     ("It now answers technicians." if int(latest.version) == int(serving.version) else
                      f"It passed, but version {serving.version} is serving after a roll back.")]
            if recipe["edition"] == "2-corrected":
                lines.append("Your manual owner: confirm the restored warning in the printed edition too.")
            return lines
        lines = [f"Held: technicians still get answers from version {serving.version}.",
                 f"{new}. {len(unsafe)} of {len(safety)} safety questions failed."]
        old_text = {p["page"]: p["text"] for p in self.pages("1")}
        now = self.pages(recipe["edition"])
        dropped = [w for w in _warnings(old_text.values()) if w not in _warnings(p["text"] for p in now)]
        if dropped:
            lines.append(f"Your manual owner: the new edition no longer carries this warning. "
                         f"Restore it or confirm why not: \"{dropped[0].removeprefix('WARNING: ')}\"")
        if recipe["cut"] != "section" or not recipe["keep_warnings"]:
            lines.append("Our engineer: change how the manual is cut for search, then run the 30 questions again.")
        if any(r["error"] for r in results):
            lines.append("Our engineer: some answers never arrived. Run the build again.")
        lines.append("Until then the old answers stay in use. Where the new edition changed a value, "
                     "technicians should check the printed new edition.")
        return lines


def _covered(passages: list[dict]) -> list[int]:
    return sorted({n for p in passages for n in p.get("pages", [p["page"]])})


def _warnings(texts) -> list[str]:
    return [line[2:] for text in texts for line in text.splitlines() if line.startswith("> ")]

"""Builds are MLflow runs, versions live in the MLflow registry, and the alias champion is what serves."""

import os
import threading
import time
from pathlib import Path

from . import (
    answer,
    checks,
    configs,
    env,
    pages,
    rules,
)
from .assistant import Assistant, build_id
from .questions import BY_ID, QUESTIONS

import mlflow  # isort: skip
from mlflow import MlflowClient  # isort: skip
from mlflow.entities import Feedback  # isort: skip
from mlflow.genai.scorers import scorer  # isort: skip

BASE = "packline-assistant"
MODEL_FILE = str(Path(__file__).with_name("assistant_model.py"))
MAX_VISITORS = 100
ASKS_KEPT = 200


@scorer(name="search")
def search_scorer(outputs, expectations):
    ok, why = checks.search_check(expectations["page"], outputs["passages"])
    return Feedback(value=ok, rationale=why)


@scorer(name="grounding")
def grounding_scorer(outputs):
    ok, why = checks.grounding_check(outputs["text"], outputs["passages"])
    return Feedback(value=ok, rationale=why)


@scorer(name="answer")
def answer_scorer(outputs, expectations):
    ok, why = checks.answer_check(outputs["text"], expectations)
    return Feedback(value=ok, rationale=why)


class Registry:
    def __init__(self, state):
        self.state = Path(state).resolve()
        self.state.mkdir(parents=True, exist_ok=True)
        self.pages_path = str(self.state / "manual_pages")
        uri = f"sqlite:///{self.state}/mlflow.db"
        mlflow.set_tracking_uri(uri)
        mlflow.set_registry_uri(uri)
        self.client = MlflowClient()
        for name in ("builds", "serving"):
            if not self.client.get_experiment_by_name(name):
                self.client.create_experiment(name, artifact_location=(self.state / "artifacts" / name).as_uri())
        self.builds = self.client.get_experiment_by_name("builds").experiment_id
        self.serving = self.client.get_experiment_by_name("serving").experiment_id
        self.lock = threading.RLock()
        self.asked = 0
        if not self.client.search_registered_models(f"name = '{BASE}'"):
            self._seed()

    # ---- builds

    def _evaluate(self, config, visitor, progress):
        """One MLflow run: 30 questions, three scorers, the assistant logged as a model."""
        rows = pages.read(self.pages_path, config["edition"])
        latest = pages.read(self.pages_path, "ed4")
        page_of = {r["key"]: r["page"] for r in rows}
        assistant = Assistant(config, self.pages_path)
        done = []
        deadline = time.monotonic() + 15

        @mlflow.trace(name="assistant")
        def predict(question_id):
            out = assistant.run(BY_ID[question_id]["question"], deadline)
            done.append(question_id)
            progress(len(done))
            return out

        data = [{"inputs": {"question_id": q["id"]},
                 "expectations": {"page": page_of.get(q["section"], 0), "must": q["must"], "never": q["never"]}}
                for q in QUESTIONS]
        mlflow.set_experiment(experiment_id=self.builds)
        with mlflow.start_run(tags={"visitor": visitor}) as run:
            mlflow.log_params({**config, "edition_fingerprint": pages.fingerprint(rows),
                               "delta_table_version": pages.VERSION[config["edition"]],
                               "key_edition_fingerprint": pages.fingerprint(latest),
                               "answer_source": answer.source()})
            table = mlflow.genai.evaluate(data=data, predict_fn=predict,
                                          scorers=[search_scorer, grounding_scorer, answer_scorer]).result_df
            results = self._results(table, page_of)
            got = rules.scores(results)
            mlflow.log_metrics({f"{step}_passed": n for step, n in got.items()})
            mlflow.log_param("answered_by", "; ".join(sorted({r["by"] for r in results}))[:500])
            mlflow.log_dict(results, "results.json")
            info = mlflow.pyfunc.log_model(name="assistant", python_model=MODEL_FILE,
                                           model_config={**config, "pages_path": self.pages_path},
                                           pip_requirements=["mlflow-skinny"])
        return {"run_id": run.info.run_id, "source": info.model_uri, "results": results, "scores": got}

    def _results(self, table, page_of):
        by_id = {}
        for row in table.to_dict("records"):
            qid = row["request"]["question_id"]
            out = row["response"] if isinstance(row["response"], dict) else None
            q = BY_ID[qid]
            result = {"id": qid, "safety": q["safety"], "page": page_of.get(q["section"]),
                      "text": out["text"] if out else "", "by": out["by"] if out else "no answer",
                      "failed": out is None or out["failed"],
                      "pages": sorted({p for c in out["passages"] for p in c["pages"]}) if out else [],
                      "cited": sorted(checks.cited_pages(out["text"])) if out else []}
            for step in rules.FLOORS:
                result[step] = row.get(f"{step}/value") in (True, "yes")
                why = row.get(f"{step}/rationale")
                result[f"{step}_why"] = why if isinstance(why, str) else "The check did not run."
            by_id[qid] = result
        return [by_id[q["id"]] for q in QUESTIONS if q["id"] in by_id]

    def results(self, run_id):
        return mlflow.artifacts.load_dict(f"runs:/{run_id}/results.json")

    def _register(self, name, built, tags):
        return self.client.create_model_version(name, built["source"], run_id=built["run_id"], tags=tags)

    def _seed(self):
        # The starting versions are always built from the recorded answers, so every install starts alike.
        gateway = os.environ.pop("LLM_GATEWAY_URL", None)
        try:
            self._seed_versions()
        finally:
            if gateway is not None:
                os.environ["LLM_GATEWAY_URL"] = gateway

    def _seed_versions(self):
        self.client.create_registered_model(BASE)
        pages.write(self.pages_path)
        served = None
        for config in [*configs.HISTORY, configs.NEW_EDITION]:
            built = self._evaluate(config, "seed", lambda n: None)
            tags = {"build": build_id(config), "repairs": "", "edition": config["edition"]}
            if config is configs.NEW_EDITION:
                verdict = rules.judge(built["results"], self.results(served.run_id))
                tags |= {"decision": "released" if verdict["released"] else "held", "against": served.version}
                served_version = served.version
            else:
                tags |= {"decision": "released earlier", "against": ""}
            version = self._register(BASE, built, tags)
            if config is not configs.NEW_EDITION:
                served = version
        self.client.set_registered_model_alias(BASE, "champion", served_version)
        self.client.set_registered_model_tag(BASE, "history", "1,2,3")
        self.client.set_registered_model_tag(BASE, "last", "4")

    # ---- a visitor's own copy of the registry

    def name_for(self, visitor):
        own = f"{BASE}-{visitor}"
        return own if visitor and self.client.search_registered_models(f"name = '{own}'") else BASE

    def fork(self, visitor):
        """A visitor's first change gets its own registered model, so no one else sees it."""
        with self.lock:
            name = self.name_for(visitor)
            if name != BASE:
                return name
            self._make_room()
            name = f"{BASE}-{visitor}"
            base = self.client.get_registered_model(BASE)
            self.client.create_registered_model(name, tags=dict(base.tags))
            for v in sorted(self.versions(BASE), key=lambda v: int(v.version)):
                self.client.create_model_version(name, v.source, run_id=v.run_id, tags=dict(v.tags))
            self.client.set_registered_model_alias(name, "champion", self.champion(BASE).version)
            return name

    def _make_room(self):
        own = [m for m in self.client.search_registered_models(max_results=1000) if m.name != BASE]
        for model in sorted(own, key=lambda m: m.last_updated_timestamp)[:max(0, len(own) - MAX_VISITORS + 1)]:
            self.forget(model.name.removeprefix(f"{BASE}-"))

    def forget(self, visitor):
        with self.lock:
            name = self.name_for(visitor)
            if name == BASE:
                return
            runs = self.client.search_runs([self.builds], filter_string=f"tags.visitor = '{visitor}'")
            for run in runs:
                traces = self.client.search_traces(locations=[self.builds], max_results=100,
                                                   filter_string=f"metadata.mlflow.sourceRun = '{run.info.run_id}'")
                if traces:
                    self.client.delete_traces(self.builds, trace_ids=[t.info.trace_id for t in traces])
                self.client.delete_run(run.info.run_id)
            self.client.delete_registered_model(name)

    def versions(self, name):
        return sorted(self.client.search_model_versions(f"name = '{name}'"), key=lambda v: int(v.version))

    def version(self, name, number):
        return self.client.get_model_version(name, str(number))

    def champion(self, name):
        return self.client.get_model_version_by_alias(name, "champion")

    # ---- the visitor's three changes

    def build(self, visitor, repair, progress=lambda n: None):
        """Adds one repair to the last build, judges it, and moves champion only if it passes."""
        with self.lock:
            name = self.fork(visitor)
            last = self.version(name, self.client.get_registered_model(name).tags["last"])
            repairs = [r for r in configs.REPAIRS if r == repair or r in last.tags["repairs"].split(",")]
            config = configs.with_repairs(repairs)
            serving = self.champion(name)
            same = [v for v in self.versions(name) if v.tags["build"] == build_id(config)]
            if same:
                version = same[0]
                candidate = self.results(version.run_id)
            else:
                built = self._evaluate(config, visitor, progress)
                version = self._register(name, built, {"build": build_id(config), "edition": config["edition"],
                                                       "repairs": ",".join(repairs), "decision": "held",
                                                       "against": serving.version})
                candidate = built["results"]
            if str(version.version) != str(serving.version):
                verdict = rules.judge(candidate, self.results(serving.run_id))
                self._tag(name, version.version, "against", serving.version)
                self._tag(name, version.version, "decision", "released" if verdict["released"] else "held")
                if verdict["released"]:
                    history = self.client.get_registered_model(name).tags["history"]
                    self.client.set_registered_model_alias(name, "champion", version.version)
                    self.client.set_registered_model_tag(name, "history", f"{history},{version.version}")
            self.client.set_registered_model_tag(name, "last", version.version)
            env.give_back_memory()
            return version.version

    def _tag(self, name, version, key, value):
        self.client.set_model_version_tag(name, str(version), key, str(value))

    def rollback(self, visitor):
        with self.lock:
            history = self.client.get_registered_model(self.name_for(visitor)).tags["history"].split(",")
            if len(history) < 2:
                raise ValueError("This is the first version. There is nothing to roll back to.")
            name = self.fork(visitor)
            left = history.pop()
            self.client.set_registered_model_alias(name, "champion", history[-1])
            self.client.set_registered_model_tag(name, "history", ",".join(history))
            self._tag(name, left, "decision", "rolled back")
            self._tag(name, left, "against", history[-1])
            self.client.set_registered_model_tag(name, "last", left)

    # ---- serving

    def ask(self, visitor, question_id, other):
        """Loads the model behind the alias champion, and the other version by its number."""
        with self.lock:
            name = self.name_for(visitor)
            mlflow.set_experiment(experiment_id=self.serving)
            serving = self.champion(name)
            out = []
            for uri, version in ((f"models:/{name}@champion", serving), (f"models:/{name}/{other}", None)):
                version = version or self.version(name, other)
                began = time.monotonic()
                with mlflow.start_span("assistant") as span:
                    span.set_inputs({"question_id": question_id, "model": uri})
                    reply = mlflow.pyfunc.load_model(uri).predict({"question_id": question_id})
                    span.set_outputs(reply)
                out.append({"version": int(version.version), "edition": version.tags["edition"],
                            "text": reply["text"], "by": reply["by"], "build": reply["build"],
                            "pages": sorted({p for c in reply["passages"] for p in c["pages"]}),
                            "cited": sorted(checks.cited_pages(reply["text"])),
                            "seconds": round(time.monotonic() - began, 2)})
            self.asked += 1
            if self.asked % ASKS_KEPT == 0:
                self.client.delete_traces(self.serving, max_timestamp_millis=int(time.time() * 1000))
            env.give_back_memory()
            return out

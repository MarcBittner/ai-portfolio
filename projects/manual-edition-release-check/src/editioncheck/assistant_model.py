"""The assistant as MLflow logs it: its own index, its own search, and a writer."""

import json

import mlflow
from mlflow.pyfunc import PythonModel

from editioncheck import writer
from editioncheck.search import search


class Assistant(PythonModel):
    def load_context(self, context):
        with open(context.artifacts["index"]) as f:
            self.index = json.load(f)

    def predict(self, context, model_input, params=None):
        question, live = model_input["question"], model_input.get("live", False)
        with mlflow.start_span("search", span_type="RETRIEVER") as span:
            span.set_inputs({"question": question})
            found = search(self.index["passages"], question, self.index["top"])
            span.set_outputs(found)
        with mlflow.start_span("answer", span_type="LLM") as span:
            span.set_inputs({"question": question, "pages": [p["page"] for p in found]})
            out = self._write(question, found, live, model_input.get("visitor", ""))
            span.set_outputs(out)
        return {**out, "passages": found}

    def _write(self, question, found, live, visitor):
        if live:
            try:
                return {**writer.gateway(question, found, visitor), "note": ""}
            except Exception as e:  # noqa: BLE001 - any gateway trouble ends in the plain rule
                return {**writer.rule_based(question, found),
                        "note": f"The live model did not answer ({type(e).__name__}), so a plain rule did."}
        saved = writer.recorded(question, found)
        if saved:
            return {**saved, "note": ""}
        raise LookupError("no recorded answer for these passages")


mlflow.models.set_model(Assistant())

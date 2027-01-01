"""The assistant one version serves: its edition, its cuts, its search and its answer step."""

import hashlib
import json

from . import (
    answer,
    env,  # noqa: F401
    index,
)
from . import pages as store

import mlflow  # isort: skip
from mlflow.entities import SpanType  # isort: skip


def build_id(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:10]


class Assistant:
    def __init__(self, config, pages_path):
        self.config = config
        self.pages = store.read(pages_path, config["edition"])
        self.chunks = index.build(self.pages, config["chunking"], config["size"], config["attach"])

    def run(self, question, deadline=None):
        with mlflow.start_span("search", span_type=SpanType.RETRIEVER) as span:
            span.set_inputs({"question": question})
            found = index.search(self.chunks, question, self.config["top_k"])
            span.set_outputs([{"page_content": c["text"], "metadata": {"pages": c["pages"]}} for c in found])
        with mlflow.start_span("answer", span_type=SpanType.LLM) as span:
            span.set_inputs({"question": question})
            reply = answer.answer(question, found, deadline)
            span.set_outputs(reply)
        return {**reply, "passages": found, "build": build_id(self.config)}

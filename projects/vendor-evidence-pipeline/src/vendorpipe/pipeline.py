"""The ingestion worker, shaped like an AWS Lambda reading an SQS batch with partial batch failure."""
import hashlib

from . import index, parse
from .tracing import span


class Worker:
    def __init__(self, store: index.Index, files: dict[str, bytes], tracer, ocr: bool = True, size: int = 400, hard: bool = False):
        self.index, self.files, self.tracer = store, files, tracer
        self.ocr, self.size, self.hard = ocr, size, hard
        self.done: dict[str, str] = {}
        self.log: list[dict] = []

    def _process(self, record: dict) -> None:
        name = record["body"]["file"]
        attempt = record["attributes"]["ApproximateReceiveCount"]
        data = self.files[name]
        key = hashlib.sha256(name.encode() + b"\0" + data).hexdigest()
        entry = {"message": record["messageId"], "file": name, "attempt": attempt}
        if key in self.done:
            self.log.append({**entry, "result": "skipped duplicate", "parser": self.done[key], "chunks": 0})
            return
        with span(self.tracer, "ingest.parse", file=name, attempt=attempt) as s:
            try:
                parser, pages = parse.parse(name, data, self.ocr)
            except parse.ParseError as e:
                self.log.append({**entry, "result": f"failed: {e}", "parser": "", "chunks": 0})
                raise
            s.set_attribute("parser", parser)
        with span(self.tracer, "ingest.embed", file=name) as s:
            rows = [{"doc": name, "where": where, "text": piece, "vector": index.embed(piece)}
                    for where, text in pages for piece in index.chunk(text, self.size, self.hard)][:200]
            self.index.replace(name, rows)
            s.set_attribute("chunks", len(rows))
        self.done[key] = parser
        self.log.append({**entry, "result": "indexed", "parser": parser, "chunks": len(rows)})

    def handler(self, event: dict, context=None) -> dict:
        failures = []
        for record in event["Records"]:
            try:
                self._process(record)
            except parse.ParseError as e:
                failures.append({"itemIdentifier": record["messageId"], "error": str(e)})
        return {"batchItemFailures": failures}

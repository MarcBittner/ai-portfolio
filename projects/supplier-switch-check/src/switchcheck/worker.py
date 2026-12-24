"""The calculator process: one job per line in, one reply per line out."""
import json
import sys
import time

from .causes import DEFINITION_CAUSES, SUPPLIER_CAUSES
from .compare import compare
from .definitions import DIRECTORY, choose
from .exchange import check


def describe() -> dict:
    versions = {}
    for path in sorted(DIRECTORY.glob("*.yaml")):
        d = choose({"base": path.stem, "edit": None})
        versions[path.stem] = {
            "version": d.version, "note": d.data.get("note", ""), "hash": d.hash, "main": d.data["windows"]["main"],
            "attributes": {n: {"label": d.label(n), "template": a["label"], "unit": a["unit"], "window": a.get("window")}
                           for n, a in d.attributes.items()},
        }
    causes = {**SUPPLIER_CAUSES, **DEFINITION_CAUSES}
    return {"definitions": versions, "causes": {k: {"text": text, "rule": rule} for k, (text, rule) in causes.items()}}


def answer(line: str) -> dict:
    number = 0
    try:
        job = json.loads(line)
        number = job["id"] if isinstance(job, dict) and isinstance(job.get("id"), int) else 0
        check("job", job)
        started = time.perf_counter_ns()
        body = {"description": describe()} if job["op"] == "describe" else compare(job)
        reply = {"id": number, "ok": True, "micros": (time.perf_counter_ns() - started) // 1000, **body}
        check("reply", reply)
        return reply
    except Exception as e:  # noqa: BLE001 - one bad person must not end the run, and the message must not repeat the person's data
        kind = type(e).__name__
        return {"id": number, "ok": False, "error": f"{kind}: {e}" if kind in ("DoesNotFit", "BadDefinition") else kind}


def main() -> None:
    for line in sys.stdin:
        print(json.dumps(answer(line), separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()

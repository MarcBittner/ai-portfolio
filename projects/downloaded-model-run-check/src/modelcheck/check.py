"""The company rule: four checks on the bytes of one model file."""

import hashlib
import io
import json
import pickletools
from pathlib import Path

from safetensors import deserialize

from . import convert

SAMPLES = Path(__file__).parent / "samples"
# Full names as in the public licence list on huggingface.co/docs/hub/repositories-licenses.
LICENCES = {
    "apache-2.0": "apache-2.0 (Apache license 2.0)",
    "mit": "mit (MIT)",
    "cc-by-nc-4.0": "cc-by-nc-4.0 (Creative Commons Attribution Non Commercial 4.0)",
}


def catalog():
    return {record["name"]: record for record in json.loads((SAMPLES / "catalog.json").read_text())}


def sample(name):
    return (SAMPLES / name).read_bytes()


def _instructions(data, wanted):
    """The lines of the file's own instruction listing that fetch and call something not allowed."""
    out = io.StringIO()
    pickletools.dis(data, out)
    lines = [" ".join(line.split(":", 1)[1].split()[1:]) for line in out.getvalue().splitlines() if ":" in line[:8]]
    lines = [line for line in lines if line and not line.startswith(("MEMOIZE", "BINPUT", "LONG_BINPUT"))]
    shown = []
    for name in wanted:
        module, _, func = name.rpartition(".")
        start = next((i for i, line in enumerate(lines) if line.endswith(repr(module))), None)
        if start is None:
            start = next((i for i, line in enumerate(lines) if f"{module} {func}" in line), None)
        if start is None:
            continue
        end = next((i for i in range(start, len(lines)) if lines[i] == "REDUCE"), min(start + 7, len(lines) - 1))
        shown += lines[start : end + 1]
    return [line[:160] for line in shown[:12]]


def _read(data):
    """What the bytes are, whatever the file is called."""
    try:
        tensors = deserialize(data)
    except Exception:
        tensors = None
    if tensors is not None:
        return "safetensors", tensors
    return ("pickle" if data[:1] == b"\x80" else "unknown"), None


def check(name, data, record, allowed_licences):
    fingerprint = hashlib.sha256(data).hexdigest()
    kind, tensors = _read(data)
    instructions, extra, unreadable, why = [], [], None, None

    if kind == "safetensors":
        contents = (True, f"The safetensors library read it: {len(tensors)} blocks of numbers, no instructions.")
    elif kind == "pickle":
        try:
            found = convert.imports(data)
            extra = convert.outside_list(data)
        except convert.Refused as e:
            unreadable = str(e)
            contents = (False, f"Refused because {unreadable}.")
        else:
            if extra:
                instructions = _instructions(data, extra)
                flagged = [f"{m}.{n}" for m, n, safety in found if safety == "dangerous"]
                says = " exec is Python's command for running any code." if "builtins.exec" in extra else ""
                why = f"Holds an instruction to fetch and run {', '.join(extra)}.{says}"
                rated = f"The scanner picklescan rates {', '.join(flagged)} dangerous." if flagged else why
                contents = (False, rated)
            else:
                listed_ok = "all on the allowed list for plain numbers."
                contents = (True, f"The scanner picklescan lists {len(found)} functions it would fetch, {listed_ok}")
    else:
        unreadable = "it is neither safetensors nor pickle"
        contents = (False, "Refused because the file is neither safetensors nor pickle.")

    matches = fingerprint == record["sha256"]
    formats = {
        "safetensors": "safetensors: a format that holds only numbers and labels.",
        "pickle": "pickle: an old Python format that can run code when the file is opened.",
        "unknown": "Not a known model format.",
    }
    licence = record["licence"]
    listed = ", ".join(allowed_licences)
    if record.get("copy_of"):
        same = "Same bytes as the copy made here"
        compared = f"SHA-256 (a code computed from the bytes) of the copy when made {record['sha256'][:12]}…"
        compared += f", now {fingerprint[:12]}…. It was made from {record['copy_of']}, which matched its publisher's."
    else:
        same = "Same bytes as published"
        compared = f"Fingerprint (SHA-256, a code computed from the bytes): published {record['sha256'][:12]}…"
        compared += f", this file {fingerprint[:12]}…" + ("" if matches else ". They differ.")
    checks = [
        {
            "id": "contents",
            "label": "Nothing in it runs when opened" if kind == "pickle" else "Holds only data",
            "ok": contents[0],
            "detail": contents[1],
        },
        {
            "id": "fingerprint",
            "label": same,
            "ok": matches,
            "detail": compared,
        },
        {"id": "format", "label": "Safe file format", "ok": kind == "safetensors", "detail": formats[kind]},
        {
            "id": "licence",
            "label": "Licence allowed here",
            "ok": licence in allowed_licences,
            "detail": f"Licence {LICENCES.get(licence, licence)}. The rule allows: {listed}.",
        },
    ]
    failed = [c for c in checks if not c["ok"]]

    blocked = None
    if kind == "safetensors":
        blocked = "it is already safetensors"
    elif not matches:
        blocked = "its fingerprint does not match the published one"
    elif unreadable:
        blocked = unreadable
    elif extra:
        blocked = f"{', '.join(extra)} is not on the allowed list"

    reasons = {
        "contents": why or contents[1],
        "fingerprint": "The content does not match the published fingerprint, so it is not the file that was released.",
        "format": "It is in the old pickle format, which can run code when opened. Only safetensors may run here.",
        "licence": f"The company does not allow the licence {licence}.",
    }
    return {
        "file": name,
        "verdict": "refused" if failed else "allowed",
        "reason": reasons[failed[0]["id"]] if failed else "All four checks passed.",
        "checks": checks,
        "instructions": instructions,
        "licence": licence,
        "fingerprint": fingerprint,
        "can_convert": blocked is None,
        "convert_blocked": blocked,
    }

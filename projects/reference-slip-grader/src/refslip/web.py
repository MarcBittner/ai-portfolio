"""The page and its three read-only addresses. Nothing a visitor sends is stored or run."""

import io
import json
import os
import zipfile
from functools import cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import grade
from .layout import FRESH, KNOWN, LIMIT, REFERENCE_STRENGTH

HERE = Path(__file__).parent
DATA = HERE / "data"
PLATES = ("slips", "holds")
ANSWERS = (("a", "Answer A", "short instruction"), ("b", "Answer B", "longer instruction"))
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
NUMBERS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight")


def word(n: int) -> str:
    return NUMBERS[n] if n < len(NUMBERS) else str(n)


def csv_of(plate: str) -> str:
    return (DATA / f"plate-{plate}.csv").read_text()


def answer_text(key: str, plate: str) -> str:
    return (DATA / "answers" / f"{key}-{plate}.txt").read_text()


def instruction_of(key: str) -> str:
    prompt = (DATA / "prompts" / f"{key}-slips.txt").read_text()
    return prompt.split("Instruction: ", 1)[1].split("\n\n", 1)[0]


@cache
def plate_view(plate: str) -> dict:
    """What the picture needs: each cup's strength as read, before any grading."""
    info = grade.prepare(csv_of(plate))
    cups = grade.read_plate(csv_of(plate))
    slope, start = grade.fit_line(list(KNOWN.values()), [cups[p][2] for p in KNOWN])
    return {
        "limit": LIMIT,
        "reference_strength": REFERENCE_STRENGTH,
        "cups": [
            {"position": p, "kind": info["kinds"][p], "strength": round((cups[p][2] - start) / slope, 2)}
            for p in sorted(cups)
        ],
    }


def graded(key: str, answer_plate: str, on_plate: str) -> dict:
    return grade.grade(csv_of(on_plate), answer_text(key, answer_plate))


def card(key: str, title: str, short: str, plate: str) -> dict:
    result = graded(key, plate, plate)
    return {
        "key": key,
        "title": title,
        "short": short,
        "instruction": instruction_of(key),
        "raw": answer_text(key, plate).strip(),
        **result,
    }


def moved(cards: list) -> dict:
    """What changed between the two plates, worked out from gradings made now."""
    before = [graded(key, "slips", "slips") for key, _, _ in ANSWERS]
    old = graded("b", "slips", "holds")
    held = len(old["answer"]["open"])
    failed = [rule["n"] for rule in old["rules"] if not rule["ok"]]
    open_before = len(grade.analyse(csv_of("slips"))["open"])
    open_now = len(grade.analyse(csv_of("holds"))["open"])

    def passes(results):
        n = sum(r["verdict"] == "pass" for r in results)
        return "both pass" if n == len(results) else f"{word(n)} answer{'' if n == 1 else 's'} passed"

    why = []
    if 5 in failed:
        why.append("it asks for a reading that nothing needs")
    if 3 in failed:
        why.append("it holds cups open that are clearly below")
    line = (
        f"Before: {word(open_before)} cups open, {passes(before)}. "
        f"Now: {'none' if not open_now else word(open_now)} open, {passes(cards)}."
    )
    verdict = "would now fail" if old["verdict"] == "fail" else "would still pass"
    earlier = f"The earlier answer that held {word(held)} cups back {verdict}"
    earlier += f": {' and '.join(why)}." if why else "."
    late = old["answer"]["open"]
    readings = [c["strength"] for c in plate_view("holds")["cups"] if c["position"] in late]
    cause = (
        f"{grade.cap(grade.names(late))} read {min(readings):.0f} to {max(readings):.0f} on both plates: "
        "in this made-up case it was the reference cups that had faded."
    )
    return {"line": line, "earlier": earlier, "cause": cause, "old": old}


@cache
def results(plate: str) -> dict:
    info = grade.analyse(csv_of(plate))
    cards = [card(*answer, plate) for answer in ANSWERS]
    sure, opened = len(info["sure"]), len(info["open"])
    close = info["too_close"]
    rest = f"{word(opened)} are open" if opened else "no cup is open"
    summary = f"In these readings {word(sure)} cups hold either way and {rest}."
    if close:
        one = len(close) == 1
        summary += (f" {grade.cap(grade.names(close))} {'is' if one else 'are'} too close to the limit to call, "
                    f"so either place is accepted for {'it' if one else 'them'}.")
    return {
        "plate": plate,
        "summary": summary,
        "marks": {"open": info["open"], "close": close},
        "answers": cards,
        "moved": moved(cards) if plate == "holds" else None,
        "rules": json.loads((DATA / "rules.json").read_text()),
        "fresh": FRESH,
    }


SHAPES = {"even": "even fall", "half": "fall from half time", "step": "one sudden step", "none": "no fall"}


def count_view() -> dict:
    """The stored count, with the places where the grader does worst picked out of it."""
    stored = json.loads((DATA / "count.json").read_text())

    def worst(right):
        return max(
            (bad / n, bad, n, row["label"], SHAPES[shape])
            for row in stored["rows"] if row["right"] is right
            for shape, (bad, n) in row["grader"].items() if n >= 30
        )

    _, passed, of_passed, wrong_label, wrong_shape = worst(False)
    _, failed, of_failed, right_label, right_shape = worst(True)
    stored["weakest"] = (
        f"Still weakest: \u201c{wrong_label}\u201d passed {passed} of {of_passed} times ({wrong_shape}), and "
        f"\u201c{right_label}\u201d failed {failed} of {of_failed} times ({right_shape})."
    )
    del stored["check"], stored["set_aside_effect"]
    return stored


def task_zip() -> bytes:
    """The task to take away: plate, question, answer form, rules and grader."""
    form = {"above": [], "first_choice": None, "open": [], "repeat": None, "reason": ""}
    files = {
        "plate.csv": csv_of("slips"),
        "question.txt": (DATA / "prompts" / "b-slips.txt").read_text(),
        "answer.json": json.dumps(form, indent=1) + "\n",
        "rules.json": (DATA / "rules.json").read_text(),
        "README.txt": "Put an answer in answer.json, then run with Python 3.11 or newer:\n\n"
        "    python -m refslip.grade plate.csv answer.json\n\n"
        "Exit status: 0 pass, 1 fail, 2 could not be read.\nThe plate and all readings are made up.\n",
        **{f"refslip/{name}": (HERE / name).read_text() for name in ("__init__.py", "layout.py", "grade.py")},
        "refslip/data/settings.json": (DATA / "settings.json").read_text(),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return buffer.getvalue()


def respond(target: str):
    """Returns status, content type and body for a GET."""
    url = urlsplit(target)
    if url.path in STATIC:
        name, kind = STATIC[url.path]
        return 200, kind, (HERE / "static" / name).read_bytes()
    if url.path == "/health":
        return 200, "application/json", b'{"ok": true}'
    if url.path == "/task.zip":
        return 200, "application/zip", task_zip()
    if url.path == "/api/count":
        return 200, "application/json", json.dumps(count_view()).encode()
    if url.path in ("/api/plate", "/api/grade"):
        plate = parse_qs(url.query).get("plate", ["slips"])[0]
        if plate not in PLATES:
            return 422, "application/json", b'{"error": "There is no such plate."}'
        view = plate_view(plate) if url.path == "/api/plate" else results(plate)
        return 200, "application/json", json.dumps(view).encode()
    return 404, "application/json", b'{"error": "Nothing is here."}'


class Handler(BaseHTTPRequestHandler):
    timeout = 20
    server_version = "refslip"
    sys_version = ""

    def _send(self, body_wanted: bool):
        status, kind, body = respond(self.path)
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'")
        self.send_header("Cache-Control", "no-cache")
        if kind == "application/zip":
            self.send_header("Content-Disposition", 'attachment; filename="grading-task.zip"')
        self.end_headers()
        if body_wanted:
            self.wfile.write(body)

    def log_message(self, *args):
        """Nothing about a visitor is written down."""

    def do_GET(self):
        self._send(True)

    def do_HEAD(self):
        self._send(False)

    def do_POST(self):
        self.send_error(405, "This page only reads.")

    do_PUT = do_PATCH = do_DELETE = do_POST


def main():
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()

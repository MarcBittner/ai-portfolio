"""Serves the one page. Takes a month, the repair yes or no, and one of four rules; nothing else."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from bankbooks import engine

PAGE = Path(__file__).parent / "web" / "index.html"
NUMBER_WORDS = ("No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten")


def store_path():
    return Path(os.environ.get("BANKBOOKS_STORE", "/tmp/bankbooks/runs.db"))


def empty_store():
    for suffix in ("", "-journal"):
        Path(f"{store_path()}{suffix}").unlink(missing_ok=True)
    store_path().parent.mkdir(parents=True, exist_ok=True)


def sentence(result):
    difference = result["difference"]
    side = "more" if difference >= 0 else "less"
    head = f"The bank shows {engine.dollars(abs(difference))} {side} than the books."
    named = sum(1 for line in result["lines"] if line["effect"] and line["cause"] != "not_explained")
    count = NUMBER_WORDS[named] if named < len(NUMBER_WORDS) else str(named)
    if result["unexplained"] or any(line["cause"] == "not_explained" for line in result["lines"]):
        return (f"{head} {count} payments are named as the cause, and "
                f"{engine.dollars(abs(result['unexplained']))} is not explained.")
    return f"{head} {count} payment{' explains' if named == 1 else 's explain'} all of it."


def stop_message(result):
    check, month = result["check"], result["month"]
    out = {
        "title": "Last night's automatic comparison stopped while checking the bank's file.",
        "short": "The dates in the file cannot be read the way the run reads them.",
        "counts": f"Of {check['lines']} lines, {check['no_date']} got no date (their month would be above 12), "
                  f"{check['other_month']} were read as another month without an error, and "
                  f"{check['lines'] - check['no_date'] - check['other_month']}, dated {engine.day_name(f'{month}-{month[5:]}')}, "
                  "came out right by chance.",
        "examples": [],
        "evidence": "",
    }
    for line in check["examples"]:
        read = f"read as {engine.day_name(line['day'])}" if line["day"] else "no such date"
        out["examples"].append(f"Line {line['line_no']}: {line['date_text']}, {read}")
    if check["reading"] == "day_first":
        number = int(month[5:])
        wrong = next((line for line in check["examples"] if line["day"]), None)
        if wrong:
            real = engine.day_name(f"2026-{number:02d}-{wrong['date_text'][:2]}")
            out["short"] = (f"The bank now writes {real} as {wrong['date_text']}; "
                            f"the comparison read it as {engine.day_name(wrong['day'])}.")
        out["evidence"] = (f"In this file the first number goes up to {check['max_first']}, so it cannot be the "
                           f"month. The second never goes above {check['max_second']}.")
    elif check["reading"] == "ask":
        out["evidence"] = "No number in this file is above 12, so the file cannot decide. A person has to."
    if check["balance_gap"]:
        out["counts"] += (f" Opening balance and lines miss the closing balance by "
                          f"{engine.dollars(abs(check['balance_gap']))}.")
    return out


def step_rows(result):
    words = {
        "Read the bank's file": "{rows_in} rows of the file in, {rows_out} rows read",
        "Check it": "{rows_in} lines in, {rows_out} have a date in the month",
        "Read the books": "{rows_in} rows in, {rows_out} entries out",
        "Pair": "{rows_in} bank lines and entries in, {rows_out} entries paired",
        "Find the cause": "{rows_in} unpaired lines and entries in, {rows_out} findings out",
        "Tie out": "{rows_in} findings in, {rows_out} sum out",
    }
    ran = {step["name"]: step for step in result["steps"]}
    rows = []
    for name in engine.STEP_NAMES:
        step = ran.get(name)
        if step:
            rows.append({"name": name, "text": words[name].format(**step), "ms": step["ms"], "sql": step["sql"]})
        else:
            rows.append({"name": name, "text": "did not run", "ms": None, "sql": ""})
    return rows


def view(month, repaired, rule, store=None):
    result = engine.run(month, repaired, rule, store=store)
    body = {"status": result["status"], "month": month, "rule": rule, "rules": engine.RULES,
            "steps": step_rows(result),
            "files": {"bank_lines": result["check"]["lines"],
                      "entries": len((engine.DATA / month / "books.csv").read_text().splitlines()) - 2}}
    if result["status"] == "stopped":
        return {**body, "stop": stop_message(result)}
    second = engine.run("2026-11", repaired, rule) if month == "2026-12" else None
    found = result["found"]
    return {
        **body,
        "sentence": sentence(result),
        "lines": result["lines"],
        "tie": result["tie"],
        "counts": result["counts"],
        "right": found["right"],
        "cashed": [p["check_no"] for p in result["pairs"] if p["pass"] == "number"],
        "names": engine.entry_names(month),
        "second": second and {"status": second["status"], "counts": second.get("counts")},
    }


def parse(raw):
    """The three accepted inputs, or None."""
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(body, dict) or set(body) != {"month", "repaired", "rule"}:
        return None
    month, repaired, rule = body["month"], body["repaired"], body["rule"]
    if month not in engine.MONTHS or type(repaired) is not bool or type(rule) is not int or rule not in engine.RULES:
        return None
    return month, repaired, rule


class Handler(BaseHTTPRequestHandler):
    server_version = "bankbooks"
    sys_version = ""
    timeout = 20

    def log_message(self, message, *args):
        # The request and its status, without the visitor's address.
        print(message % args, flush=True)

    def send(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/health":
            self.send(200, {"status": "ok"})
        elif self.path == "/api/first":
            self.send(200, view("2026-12", False, 2))
        else:
            self.send(404, {"error": "There is nothing at this address."})

    def do_POST(self):
        if self.path == "/api/reset":
            empty_store()
            self.send(200, view("2026-12", False, 2))
            return
        if self.path != "/api/run":
            self.send(404, {"error": "There is nothing at this address."})
            return
        length = self.headers.get("Content-Length", "")
        if not length.isdigit() or int(length) > 200:
            self.send(422, {"error": "Send a month, the repair yes or no, and a rule from 1 to 4."})
            return
        accepted = parse(self.rfile.read(int(length)))
        if not accepted:
            self.send(422, {"error": "Send a month, the repair yes or no, and a rule from 1 to 4."})
            return
        self.send(200, view(*accepted, store=store_path()))


def main():
    empty_store()
    port = int(os.environ.get("PORT", "8080"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()

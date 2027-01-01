"""The web server: standard library only, each visitor's state kept in memory."""

import csv
import hashlib
import html
import io
import json
import re
import secrets
import threading
from collections import OrderedDict
from datetime import date
from functools import cache
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import analysis, order, practice, records, suspects

WEB = Path(__file__).with_name("web")
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
REPORTS = ("main", "second")
BODY_LIMIT, VISITORS, APPROVALS = 4096, 500, 5
sessions, lock = OrderedDict(), threading.Lock()


class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


@cache
def result_of(name):
    return analysis.run(records.load_report(name))


@cache
def drafts_of(name):
    return {key: order.draft(result_of(name), key) for key in order.REPAIRS}


def reports():
    out = []
    for number, name in enumerate(REPORTS, 1):
        res = result_of(name)
        rec = res["records"]
        out.append({"id": name, "number": number, "serial": res["reported"],
                    "above": round(float(rec.report["Above Neighbors C"])),
                    "cabinets": len(rec.cabinets)})
    return out


def ruling(res):
    g = res["groups"]

    def of(key):
        return f"{g[key][0]} of {g[key][1]}"

    if res["verdict"] == "washer":
        return (f"Second washer away from station 3: {of(('second', 'other'))} hot. First washer at station "
                f"3: {of(('first', '3'))} hot. So station 3 and its tool do not explain the heat: with the "
                "same washer, station 3 or not makes no clear difference, and the second washer runs hotter.")
    thin = [k for k, (_, n) in g.items() if n < suspects.SMALLEST_GROUP]
    if thin == [("second", "other")]:
        return (f"At station 3 the second washer is hot in {of(('second', '3'))}, the first in "
                f"{of(('first', '3'))}. But only {g[('second', 'other')][1]} checked cabinets with the second "
                "washer were built elsewhere, so the tool may be part of the cause.").replace(
                    "only 0 checked cabinets with the second washer were", "no checked cabinet with the second washer was")
    return "The four groups are too small or too alike to name one cause."


def view(name):
    res = result_of(name)
    rec, c = res["records"], res["counts"]
    checked = [s for s in rec.readings if s != res["reported"] and suspects.usable(rec, s)]
    by_date = res["by_date"]
    return {
        "report": name,
        "verdict": res["verdict"],
        "sentence": analysis.sentence(res),
        "may": f"{c['may']} more may have it, look first: their work order took both washers and nobody "
               "noted which cabinet got which." if c["may"] else None,
        "by_date": f"Going by build date: {by_date['opened_for_nothing']} cabinets opened for nothing, "
                   f"{by_date['missed']} missed." if by_date else None,
        "groups": [{"washer": w, "station": s, "hot": res["groups"][(w, s)][0],
                    "checked": res["groups"][(w, s)][1]} for w, s in suspects.KEYS],
        "ruling": ruling(res),
        "p_values": {k: v["p"] for k, v in res["comparisons"].items()},
        "set_aside": res["set_aside"],
        "mixed_checked": len(checked) - sum(n for _, n in res["groups"].values()),
        "cabinets": [{"serial": s, "how": how, "status": rec.cabinets[s]["Status"]}
                     for s, how in sorted(res["hits"].items())],
        "safety_file": rec.safety,
        "next_checks": [{"serial": s, "washer": key[0], "station": rec.cabinets[s]["Station"],
                         "status": analysis.STATUS[rec.cabinets[s]["Status"]]}
                        for s, key in res["next_checks"]],
    }


def payload(state):
    name = state["report"]
    return {
        "reports": reports(),
        "repair": state["repair"],
        "result": view(name) if name else None,
        "orders": drafts_of(name) if name else None,
        "approved": state["approved"],
        "approvers": order.APPROVERS,
        "roles": order.ROLES,
        "practice": practice.score() if name else None,
        "stated_load": suspects.STATED_LOAD,
    }


def fresh():
    return {"report": None, "repair": "first", "approved": []}


def choose(body, key, allowed):
    value = body.get(key)
    if not isinstance(value, str) or value not in allowed:
        raise Problem(422, f"Choose a {key} from the list.")
    return value


def approve(state, body):
    name = state["report"]
    if not name:
        raise Problem(409, "Follow a failure first: there is no order to approve.")
    repair = choose(body, "repair", order.REPAIRS)
    draft = drafts_of(name)[repair]
    if draft is None:
        raise Problem(409, "The cause is not proven, so there is no change order.")
    try:
        order.check(result_of(name), draft, body)
    except order.Refused as refusal:
        raise Problem(409, str(refusal)) from None
    if any(a["repair"] == repair and a["report"] == name for a in state["approved"]):
        raise Problem(409, "This order is already approved.")
    if len(state["approved"]) >= APPROVALS:
        raise Problem(409, "Reset the sample data to approve more.")
    frozen = {"number": f"CO-{len(state['approved']) + 1:03d}", "report": name, "repair": repair,
              "name": body["name"].strip(), "role": body["role"], "date": date.today().isoformat(),
              "order": draft}
    frozen["fingerprint"] = hashlib.sha256(json.dumps(frozen, sort_keys=True).encode()).hexdigest()
    state["approved"].append(frozen)


def parts_csv(approval):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["Old line", "New line", "Quantity", "Effective serial number"])
    for line in approval["order"]["lines"]:
        writer.writerow([line["old"], line["new"], line["quantity"], line["effective_serial"]])
    return out.getvalue()


def print_page(a):
    o, e = a["order"], html.escape
    res = result_of(a["report"])

    def table(head, rows):
        cells = "".join("<tr>" + "".join(f"<td>{e(str(x))}</td>" for x in r) + "</tr>" for r in rows)
        return (f"<div class=scroll><table><tr>{''.join(f'<th>{h}</th>' for h in head)}</tr>{cells}"
                "</table></div>")

    return (
        "<!doctype html><html lang=en><meta charset=utf-8>"
        "<meta name=viewport content='width=device-width,initial-scale=1'>"
        f"<title>Change order {a['number']}</title><link rel=stylesheet href=/style.css>"
        f"<main class=print><h1>Change order {a['number']}</h1>"
        f"<p>{e(analysis.sentence(res))}</p><h3>Root cause</h3><p>{e(o['cause'])} {e(ruling(res))}</p>"
        "<h3>Corrective action: parts list, per cabinet</h3>"
        + table(["Old line", "New line", "Quantity", "Effective serial number"],
                [list(x.values()) for x in o["lines"]])
        + "<h3>Containment and what happens to each</h3>"
        + table(["Where", "Cabinets", "What"],
                [[f["where"], "" if f["count"] is None else f["count"], f["what"]] for f in o["fates"]])
        + f"<p>{e(o['site_work'])}</p>"
        + "<h3>Verification</h3>"
        + table(["Rounds", "Joints", "Worst rise %", "Over the limit"],
                [list(r.values()) for r in o["test"]["table"]])
        + f"<h3>Cost and time</h3><p>${o['cost']:,} (made-up prices), {e(o['weeks_text'])}.</p>"
        f"<h3>Approval</h3><p>{e(a['name'])}, {e(a['role'])}, {a['date']}</p>"
        f"<p class=finger>Fingerprint {a['fingerprint']}</p>"
        "<p>Made-up cabinet, parts, prices and safety file. Nothing was sent to anybody.</p>"
        "<button onclick='window.print()'>Print</button> <a href=/>Back</a></main></html>")


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version, timeout = "hotjoint", "", 20

    def log_message(self, fmt, *args):
        pass

    def send(self, status, body, kind="application/json", extra=()):
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.new_cookie:
            self.send_header("Set-Cookie", f"visit={self.new_cookie}; Path=/; HttpOnly; SameSite=Lax")
        for header in extra:
            self.send_header(*header)
        self.end_headers()
        self.wfile.write(data)

    def state(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except CookieError:
            cookie.clear()
        key = cookie["visit"].value if "visit" in cookie else ""
        if key not in sessions:
            # Nothing is stored until a visitor changes something.
            if self.command != "POST":
                return fresh()
            key = self.new_cookie = secrets.token_urlsafe(18)
            sessions[key] = fresh()
            while len(sessions) > VISITORS:
                sessions.popitem(last=False)
        sessions.move_to_end(key)
        return sessions[key]

    def do_GET(self):
        self.handle_request(self.get)

    def do_POST(self):
        self.handle_request(self.post)

    def handle_request(self, action):
        self.new_cookie = None
        try:
            try:
                url = urlsplit(self.path)
            except ValueError:
                raise Problem(404, "Nothing here.") from None
            action(url)
        except Problem as problem:
            self.close_connection = True
            self.send(problem.status, {"error": str(problem)})

    def get(self, url):
        if url.path == "/health":
            return self.send(200, {"ok": True})
        if url.path in FILES:
            name, kind = FILES[url.path]
            return self.send(200, (WEB / name).read_text(), kind)
        with lock:
            reply = self.read(url)
        self.send(200, *reply)

    def read(self, url):
        state = self.state()
        if url.path == "/api/state":
            return json.dumps(payload(state)), "application/json"
        if url.path == "/api/cabinet":
            serial = parse_qs(url.query).get("serial", [""])[0]
            name = state["report"]
            if not name or serial not in result_of(name)["hits"]:
                raise Problem(404, "That cabinet is not on the list.")
            way = {"serial": serial, "steps": analysis.steps(result_of(name), serial)}
            return json.dumps(way), "application/json"
        match = re.fullmatch(r"/order/(CO-\d{3})(\.csv|/print)", url.path)
        found = match and next((a for a in state["approved"] if a["number"] == match[1]), None)
        if not found:
            raise Problem(404, "Nothing here.")
        if match[2] == ".csv":
            attach = ("Content-Disposition", f"attachment; filename={found['number']}.csv")
            return parts_csv(found), "text/csv", [attach]
        return print_page(found), "text/html"

    def post(self, url):
        if url.path not in ("/api/follow", "/api/repair", "/api/approve", "/api/reset"):
            raise Problem(404, "Nothing here.")
        length = self.headers.get("Content-Length", "0")
        if not length.isdigit() or int(length) > BODY_LIMIT:
            raise Problem(413, "That request is too large.")
        # A form on another site cannot send this content type without a preflight.
        if self.headers.get_content_type() != "application/json":
            raise Problem(415, "Send JSON.")
        try:
            body = json.loads(self.rfile.read(int(length)) or b"{}")
        except (ValueError, RecursionError):
            body = None
        if not isinstance(body, dict):
            raise Problem(422, "Send a JSON object.")
        with lock:
            state = self.state()
            if url.path == "/api/follow":
                state["report"] = choose(body, "report", REPORTS)
            elif url.path == "/api/repair":
                state["repair"] = choose(body, "repair", order.REPAIRS)
            elif url.path == "/api/approve":
                approve(state, body)
            else:
                state.update(fresh())
            reply = json.dumps(payload(state))
        self.send(200, reply)


def make_server(port):
    return ThreadingHTTPServer(("0.0.0.0", port), Handler)

from __future__ import annotations

import json
from collections import OrderedDict
from datetime import date
from pathlib import Path

from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_GET, require_POST

from . import engine, mapping

HERE = Path(__file__).parent
DATA = HERE / "data"
AS_OF = date(2026, 7, 1)
FIRST_LIVE = "v1"
# Per-visitor promotion state, in memory on purpose: a demo reset is a restart.
STATE: OrderedDict[str, dict] = OrderedDict()

PARTNERS = {
    "northfield": ("Northfield Benefits: comma CSV, annual renewal", "northfield.csv"),
    "harbor": ("Harbor HR: pipe file, monthly renewal, divisions", "harbor.txt"),
    "bluepeak": ("Bluepeak Admin: nested JSON, July renewal", "bluepeak.json"),
    "cedar": ("Cedar Partners: new, no config yet", "cedar.txt"),
}


def _body(request) -> dict:
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _visitor(request) -> str:
    return request.headers.get("x-visitor-id", "anon")[:80]


def _state(request) -> dict:
    key = _visitor(request)
    if key not in STATE:
        STATE[key] = {"live": FIRST_LIVE, "log": []}
        while len(STATE) > 500:
            STATE.popitem(last=False)
    return STATE[key]


@require_GET
def index(request):
    return HttpResponse((HERE / "static" / "index.html").read_text())


@require_GET
def health(request):
    return JsonResponse({"ok": True})


@require_GET
def partners(request):
    out = []
    for key, (label, filename) in PARTNERS.items():
        cfg = DATA / "partners" / f"{key}.yaml"
        out.append({"id": key, "label": label, "file": (DATA / "files" / filename).read_text(),
                    "config": cfg.read_text() if cfg.exists() else ""})
    return JsonResponse({"partners": out, "as_of": AS_OF.isoformat()})


@require_POST
def run(request):
    b = _body(request)
    return JsonResponse(engine.run(str(b.get("config", "")), str(b.get("file", "")), AS_OF))


def _columns(text: str) -> dict[str, list[str]]:
    lines = [line for line in text.strip().splitlines() if line.strip()]
    if len(lines) < 2:
        return {}
    delimiter = max("|,;\t", key=lines[0].count)
    rows = engine.parse_file({"file": {"format": "csv", "delimiter": delimiter}}, text)
    return {c: [(r[c] or "") for r in rows[:6]] for c in rows[0] if c}


def draft_config(name: str, delimiter: str, proposal: dict, columns: dict) -> str:
    fields = proposal["fields"]
    col = {f: fields[f]["column"] for f in fields}
    hire = columns.get(col.get("hire_date", ""), [])
    fmt = mapping.date_format_of([v for v in hire if v]) or "%Y-%m-%d"
    lines = [f"partner: {name}", "file:", "  format: csv", f"  delimiter: {json.dumps(delimiter)}",
             f"  date_format: {json.dumps(fmt)}", "fields:"]
    lines += [f"  {f}: {json.dumps(col[f]) if f in col else 'TODO'}" for f in engine.REQUIRED]
    lines += ["values:", "  employment: {FT: full_time, PT: part_time, CT: contractor}",
              "  pet_species: {canine: dog, feline: cat}",
              "# Business terms come from the contract, not from the file. Edit before activating.",
              "renewal: {cadence: annual, month: 1}", "eligibility:",
              "  wellness: {employment: [full_time, part_time]}",
              "  accident_illness: {employment: [full_time], min_tenure_days: 60, max_pet_age: 12}"]
    return "\n".join(lines) + "\n"


@require_POST
def propose(request):
    b = _body(request)
    text = str(b.get("file", ""))
    columns = _columns(text)
    if not columns:
        return JsonResponse({"error": "paste a delimited file with a header row and at least one data row"}, status=400)
    live = _state(request)["live"]
    proposal = mapping.propose(live, columns, _visitor(request), bool(b.get("use_model", True)))
    delimiter = max("|,;\t", key=text.strip().splitlines()[0].count)
    return JsonResponse({**proposal, "version": live, "config": draft_config("cedar", delimiter, proposal, columns)})


def _board(state: dict) -> dict:
    scores = {v: mapping.score(v) for v in mapping.versions()}
    live = scores[state["live"]]
    rows = [{**s, "live": v == state["live"], "blocked": [] if v == state["live"] else mapping.gate(s, live)}
            for v, s in scores.items()]
    return {"versions": rows, "log": state["log"], "usd_per_million_tokens": mapping.USD_PER_MILLION_TOKENS}


@require_GET
def prompts(request):
    return JsonResponse(_board(_state(request)))


@require_POST
def promote(request):
    b = _body(request)
    state = _state(request)
    target, approver = str(b.get("version", "")), str(b.get("approver", "")).strip()[:60]
    versions = mapping.versions()
    if target not in versions or target == state["live"]:
        return JsonResponse({"error": "choose a version that is not already live"}, status=400)
    why = mapping.gate(mapping.score(target), mapping.score(state["live"]))
    if not approver:
        why.append("an approver name is required")
    elif approver.lower() == versions[target]["author"].lower():
        why.append("the author of a version cannot approve it")
    entry = {"n": len(state["log"]) + 1, "version": target, "replaces": state["live"], "approver": approver or "(none)",
             "result": "refused" if why else "promoted", "reasons": why}
    state["log"] = (state["log"] + [entry])[-20:]
    if not why:
        state["live"] = target
    return JsonResponse(_board(state))

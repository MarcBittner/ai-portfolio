"""Proposes a monitor for an incident that paged nobody. Rules or a model write it; the same replay judges both."""
import json
import os
import re
import threading
import time
from dataclasses import dataclass

import httpx
import numpy as np

from .data import Dataset, Incident
from .query import roll
from .replay import LIMIT, RESIDENT, replay_service
from .terraform import PAGER, File, TerraformError, read

FALSE_ALLOWED = 0.25  # false pages a week for one new monitor
AWS_DELAY = 300  # CloudWatch numbers reach Datadog minutes late, so a new monitor on them waits
WINDOWS = (5, 10)


@dataclass
class Draft:
    title: str
    query: str
    why: str
    no_data: int = 0


def suggest(service: str, tier: int, file: File, data: Dataset, incident_id: str, chat) -> dict:
    inc = next((i for i in data.incidents if i.id == incident_id and i.service == service), None)
    if inc is None:
        raise ValueError(f"{service} has no incident {incident_id}")
    rejected = []
    if chat:
        messages = _prompt(service, tier, file, data, inc)
        for _ in range(2):
            try:
                answer, label = chat(messages)
            except (OSError, ValueError, KeyError, IndexError, TypeError, RuntimeError, httpx.HTTPError):
                rejected.append("no answer came in time.")
                break
            draft, problem = _read_answer(answer)
            if draft:
                text, trial, problem = _try(draft, service, tier, file, data, inc)
                if not problem:
                    return _result(label, draft, text, trial, rejected)
            rejected.append(problem)
            messages = [*messages, {"role": "assistant", "content": answer[:2000]},
                        {"role": "user", "content": f"The replay refused this: {problem} Answer again with JSON only."}]
    draft = _by_rule(service, tier, data, inc)
    if draft:
        text, trial, problem = _try(draft, service, tier, file, data, inc)
        if not problem:
            return _result("rules", draft, text, trial, rejected)
    return {"source": "rules", "terraform": "", "trial": None, "rejected": rejected,
            "why": "No metric of this service moved clearly enough in time. It has to send a new one first."}


def _result(source, draft, text, trial, rejected):
    return {"source": source, "terraform": text, "trial": trial, "rejected": rejected, "why": draft.why}


def _try(d: Draft, service: str, tier: int, file: File, data: Dataset, inc: Incident) -> tuple[str, dict | None, str]:
    text = _render(d, service, file, inc)
    try:
        one = read(text)
    except TerraformError as e:
        return text, None, str(e)
    r = replay_service(service, tier, one, data)
    if hard := [b["text"] for b in r["blockers"] if b["kind"] in ("cannot replay", "resident data")]:
        return text, None, hard[0]
    here = next(i for i in r["incidents"] if i["id"] == inc.id)
    if here["status"] != "paged":
        why = here["monitors"][0]["why"] if here["monitors"] else "it belongs to another service"
        return text, None, f"During {inc.id} it {why.rstrip('.')}. The limit is {LIMIT[tier]} min."
    allowed = max(1.0, data.days / 7) * FALSE_ALLOWED
    if r["false_pages"] > allowed:
        return text, None, (f"It pages in time, but also {r['false_pages']} times with nothing wrong "
                            f"in {data.days:.0f} days. At most {allowed:.0f} are allowed.")
    also = [i["id"] for i in r["incidents"] if i["status"] == "paged" and i["id"] != inc.id]
    return text, {"status": "paged", "minutes": here["minutes"], "false_pages": r["false_pages"],
                  "nights": len(r["nights"]), "also": also}, ""


def _render(d: Draft, service: str, file: File, inc: Incident) -> str:
    def plain(s):
        return re.sub(r"\s+", " ", re.sub(r"[^\w .,%:;()/'-]", "", s)).strip()[:140]

    own = " ".join(m.message for m in file.monitors)
    pager = (PAGER.findall(own) or ["@pagerduty-sre"])[0]
    book = re.search(r"https?://[\w./-]+", own)
    runbook = book[0].rstrip(".") + " " if book else ""  # without one the takeover stays blocked, as it should
    key = re.sub(r"\W", "_", f"{service}_{inc.id}").lower()
    tail = re.search(r"-?[\d.]+(?:[eE][+-]?\d+)?\s*$", d.query)
    delay = f"\n  evaluation_delay = {AWS_DELAY}" if ":aws." in d.query else ""
    gone = f"\n  notify_no_data    = true\n  no_data_timeframe = {d.no_data}" if d.no_data else ""
    query = re.sub(r"[\"\\\n$%]", " ", d.query)
    return f'''# {inc.id}: {plain(d.why)}
resource "datadog_monitor" "{key}" {{
  name    = "[{service}] {plain(d.title)}"
  type    = "query alert"
  message = "{plain(d.title)}. {runbook}{pager}"
  query   = "{query}"
  monitor_thresholds {{
    critical = {tail[0].strip() if tail else 0}
  }}{delay}{gone}
  tags = ["service:{service}"]
}}
'''


def _series(service, data):
    return [s for s in data.series if s.tags.get("service") == service]


def _by_rule(service: str, tier: int, data: Dataset, inc: Incident) -> Draft | None:
    """Tries every metric of the service, whole and per group, and keeps the one that stands out most."""
    normal = np.ones(data.minutes, bool)
    for i in data.incidents:
        if i.service == service:
            normal[max(0, i.start - 15):i.end + max(WINDOWS) + 15] = False
    if not normal.any():
        return None
    rows = _series(service, data)
    options = []
    for metric in dict.fromkeys(s.metric for s in rows):
        lines = [s for s in rows if s.metric == metric]
        count = lines[0].kind == "count"
        delay = -(-AWS_DELAY // 60) if metric.startswith("aws.") else 0
        last = min(inc.start + LIMIT[tier] - delay, inc.end)
        keys = {k for s in lines for k in s.tags if k != "service" and not RESIDENT.search(k)}
        for by in [None, *sorted(k for k in keys if len({s.tags.get(k) for s in lines}) > 1)]:
            groups = {}
            for s in lines:
                groups.setdefault(s.tags.get(by) if by else None, []).append(np.nan_to_num(s.values.astype(float)))
            seen = {}
            for s in lines:
                g = s.tags.get(by) if by else None
                seen[g] = seen.get(g, False) | ~np.isnan(s.values)
            for window in WINDOWS:
                rolled = []
                for g, parts in groups.items():
                    joined = np.sum(parts, axis=0) if count else np.mean(parts, axis=0)
                    rolled.append(roll(np.where(seen[g], joined, np.nan), window, "sum" if count else "avg", True))
                for op in (">", "<"):
                    options += _thresholds(rolled, op, normal, inc.start, last, metric, by, window, count, service)
        stop = min(inc.end, data.minutes)
        if any(np.isnan(s.values[inc.start:stop]).mean() > 0.5 for s in lines):
            options += _silence(lines, normal, metric, count, service, min(10, LIMIT[tier]))
    options.sort(key=lambda o: -o[0])
    allowed = max(1.0, data.days / 7) * FALSE_ALLOWED
    best = None
    for margin, draft in options[:12]:
        r = replay_service(service, tier, read(_render(draft, service, File(), inc)), data)
        here = next(i for i in r["incidents"] if i["id"] == inc.id)
        if here["status"] == "paged" and r["false_pages"] <= allowed:
            rank = (-r["false_pages"], round(margin, 1), -here["minutes"])
            if best is None or rank > best[0]:
                best = (rank, draft)
    return best[1] if best else None


def _silence(lines, normal, metric, count, service, wait):
    """The metric stopped. The monitor keeps a real threshold as well, just above the normal range."""
    how = ("sum", ".as_count()") if count else ("avg", "")
    joined = roll(np.nanmax([s.values.astype(float) for s in lines], axis=0) if len(lines) > 1
                  else lines[0].values.astype(float), 5, how[0], True)
    if np.isnan(joined[normal]).all():
        return []
    top, middle = np.nanmax(joined[normal]), np.nanmedian(joined[normal])
    limit = _plain(_round(top + (top - middle or 1)))
    return [(0.9 if count else 1.0, Draft(
        f"{_name(metric)[1]} stopped arriving or is too high",
        f"{how[0]}(last_5m):{how[0]}:{metric}{{service:{service}}}{how[1]} > {limit}",
        "The metric itself stopped, so silence has to ring.", wait))]


NAMES = [(r"\.errors$", "Requests are failing"), (r"response_time|latency|duration", "Answers are slow"),
         (r"cpu", "CPU is high"), (r"age_of_oldest", "The queue is not moving")]


def _name(metric: str) -> tuple[str, str]:
    """A title for a person, and the bare name of the metric in words."""
    words = " ".join(re.split(r"[._]", metric)[-2:])
    return next((title for p, title in NAMES if re.search(p, metric)), f"Unusual {words}"), words.capitalize()


def _thresholds(rolled, op, normal, first, last, metric, by, window, count, service):
    sign = 1 if op == ">" else -1
    usual = max((np.nanmax(sign * v[normal]) for v in rolled if not np.isnan(v[normal]).all()), default=np.nan)
    bad = max((np.nanmax(sign * v[first:last]) for v in rolled if not np.isnan(v[first:last]).all()), default=np.nan)
    typical = np.median([np.nanmedian(sign * v[normal]) for v in rolled if not np.isnan(v[normal]).all()] or [np.nan])
    if not bad > usual or bad == typical:
        return []
    margin = (bad - usual) / (bad - typical)
    # As far above the normal range as that range is wide, but well before the level of this incident.
    room = min(0.4 * (bad - usual), max(usual - typical, 0.1 * (bad - usual)))
    limit = _round(sign * (usual + room))
    if not usual < sign * limit < bad:
        return []
    group = f" by {{{by}}}" if by else ""
    body = (f"sum(last_{window}m):sum:{metric}{{service:{service}}}{group}.as_count()" if count
            else f"avg(last_{window}m):avg:{metric}{{service:{service}}}{group}")
    where = f" in one {by.replace('_', ' ')}" if by else ""
    side = "above" if sign > 0 else "below"
    why = (f"Outside incidents the {window}-minute {'sum' if count else 'average'} never went {side} {_plain(sign * usual)}. "
           f"In this one it reached {_plain(sign * bad)} early enough to page in time.")
    return [(margin, Draft(f"{_name(metric)[0]}{where}", f"{body} {op} {_plain(limit)}", why))]


def _round(v: float) -> float:
    return float(f"{v:.2g}")


def _plain(v: float) -> str:
    return f"{float(f'{v:.3g}'):.10g}"


SYSTEM = """You are a site reliability engineer. An incident paged nobody. Write one Datadog metric monitor that would \
have paged in time and stays quiet otherwise.
Answer with one JSON object and nothing else:
{"title": "short, no numbers", "query": "...", "notify_no_data": false, "no_data_timeframe": 10, \
"why": "one plain sentence, no digits"}
Query rules: <avg|sum|min|max>(last_5m|last_10m):<avg|sum|min|max>:<metric>{service:<service>} [by {<tag>}]\
[.as_count()] <operator> <number>. Two such metrics may be divided and multiplied by a number. Use only the metrics and \
tags listed. For counts use sum(...):sum:... and .as_count(). Never group by a tag that identifies a person. \
Watch for nights: with little traffic a percentage jumps on one error, a count does not. \
If the metric stops during the incident, set notify_no_data to true. Metrics that begin with aws. are read 5 minutes late."""


def _prompt(service, tier, file, data, inc) -> list[dict]:
    normal = np.ones(data.minutes, bool)
    for i in data.incidents:
        if i.service == service:
            normal[max(0, i.start - 15):i.end + 25] = False
    lines = []
    for s in _series(service, data)[:24]:
        tags = {k: v for k, v in s.tags.items() if not RESIDENT.search(k)}
        inside = s.values[inc.start:min(inc.end, inc.start + LIMIT[tier])]
        outside = s.values[normal]
        lines.append(f"- {s.metric} {json.dumps(tags)} ({s.kind}, one value a minute): normal {_stats(outside)}; "
                     f"first {LIMIT[tier]} minutes of the incident {_stats(inside)}")
    r = replay_service(service, tier, file, data)
    here = next(i for i in r["incidents"] if i["id"] == inc.id)
    old = "\n".join(f"- {m['key']}: {m['why']}" for m in here["monitors"]) or "- none"
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": (
        f"Service: {service}\nIncident: {inc.summary[:300]}. It lasted {inc.end - inc.start} minutes.\n"
        f"The page must come within {LIMIT[tier]} minutes. At most {max(1.0, data.days / 7) * FALSE_ALLOWED:.0f} false "
        f"pages in {data.days:.0f} days.\nWhat the present monitors did:\n{old}\nMetrics:\n" + "\n".join(lines))}]


def _stats(v) -> str:
    v = v[~np.isnan(v)]
    if not len(v):
        return "no data"
    q = np.percentile(v, [0, 50, 99, 100])
    return "min {:.3g}, median {:.3g}, 99th percentile {:.3g}, max {:.3g}".format(*q)


def _read_answer(text: str) -> tuple[Draft | None, str]:
    found = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        d = json.loads(found[0]) if found else None
    except ValueError:
        d = None
    if not isinstance(d, dict) or not isinstance(d.get("query"), str):
        return None, "The answer was not the JSON that was asked for."
    why = str(d.get("why") or "")
    if re.search(r"\d", why) or not why:
        why = "Written by the model and accepted by the replay."
    wait = d.get("no_data_timeframe")
    wait = wait if isinstance(wait, int) and 1 <= wait <= 1440 else 10
    return Draft(str(d.get("title") or "Incident signal"), d["query"], why, wait if d.get("notify_no_data") is True
                 else 0), ""


class Gateway:
    """An OpenAI-compatible endpoint, with a cap so that visitors cannot run up the bill."""

    def __init__(self, url: str, per_hour: int = 60):
        self.url, self.per_hour, self.calls, self.lock = url.rstrip("/"), per_hour, [], threading.Lock()

    def __call__(self, messages: list[dict]) -> tuple[str, str]:
        with self.lock:
            now = time.time()
            self.calls = [t for t in self.calls if now - t < 3600]
            if len(self.calls) >= self.per_hour:
                raise RuntimeError("hourly limit reached")
            self.calls.append(now)
        body = {"messages": messages, "max_tokens": 700, "temperature": 0}
        if os.environ.get("LLM_MODEL"):
            body["model"] = os.environ["LLM_MODEL"]
        r = httpx.post(self.url + "/v1/chat/completions", json=body, headers={"user-agent": "pager-takeover-gate"},
                       timeout=httpx.Timeout(float(os.environ.get("LLM_TIMEOUT", "25")), connect=4))
        r.raise_for_status()
        d = r.json()
        if d.get("x_tier") == "offline":
            raise RuntimeError("no model available")
        return d["choices"][0]["message"]["content"], str(d.get("x_label") or d.get("model") or "language model")


def gateway() -> Gateway | None:
    url = os.environ.get("LLM_GATEWAY_URL")
    return Gateway(url) if url else None


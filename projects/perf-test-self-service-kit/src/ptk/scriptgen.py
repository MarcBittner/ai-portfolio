"""Plain-English service description -> validated profile -> k6 script and CI job."""
from __future__ import annotations

import json
import re
from typing import Any

SAMPLE = ("Our package registry serves GET /v2/blobs/:digest (70%) and PUT /v2/blobs/uploads (30%). "
          "It should handle 120 rps for 5 minutes with p95 under 200 ms and errors under 0.5%.")
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")


def parse(text: str) -> dict[str, Any]:
    eps = [{"method": m, "path": p, "weight": int(w) if w else 0}
           for m, p, w in re.findall(r"\b(GET|POST|PUT|PATCH|DELETE)\s+(/[\w/:.\-{}]*)\s*(?:\((\d+)\s*%\))?", text)]
    if eps and not all(e["weight"] for e in eps):
        even = 100 // len(eps)
        eps = [{**e, "weight": e["weight"] or even} for e in eps]
    num = lambda pat, cast=float: cast(m.group(1)) if (m := re.search(pat, text, re.I)) else None  # noqa: E731
    name = re.search(r"\b(?:our|the)\s+([a-z][\w\- ]{2,40}?)\s+(?:serves|handles|exposes|has)\b", text, re.I)
    return {"service": re.sub(r"\W+", "-", name.group(1).lower()).strip("-") if name else "service-under-test", "endpoints": eps,
            "rps": num(r"(\d+(?:\.\d+)?)\s*rps"), "duration_min": num(r"for\s+(\d+)\s*min", int) or 5,
            "p95_ms": num(r"p95\s*(?:under|below|<)\s*(\d+)\s*ms"), "err_pct": num(r"errors?\s*(?:under|below|<)\s*(\d+(?:\.\d+)?)\s*%")}


def validate(p: dict[str, Any], source_text: str = "") -> list[str]:
    errs = []
    eps = p.get("endpoints") or []
    if not eps:
        errs.append("no endpoints found (write them as METHOD /path)")
    for e in eps:
        if e.get("method") not in METHODS or not str(e.get("path", "")).startswith("/"):
            errs.append(f"bad endpoint {e}")
        elif source_text and e["path"] not in source_text:
            errs.append(f"endpoint {e['path']} does not appear in the description")
    if eps and sum(int(e.get("weight", 0)) for e in eps) != 100:
        errs.append("endpoint weights must add up to 100")
    for key, lo, hi in (("rps", 1, 2000), ("p95_ms", 5, 10000), ("err_pct", 0.01, 50), ("duration_min", 1, 30)):
        v = p.get(key)
        if v is None:
            errs.append(f"{key} missing")
        elif not lo <= v <= hi:
            errs.append(f"{key}={v} outside {lo}..{hi}")
    return errs


def k6_script(p: dict[str, Any]) -> str:
    rps, dur = int(p["rps"]), int(p["duration_min"])
    calls = []
    cum = 0
    for e in p["endpoints"]:
        cum += int(e["weight"])
        body = ", JSON.stringify({ sample: true })" if e["method"] in ("POST", "PUT", "PATCH") else ""
        path = re.sub(r":(\w+)|\{(\w+)\}", lambda m: "${__ENV.ID || 'sample-id'}", e["path"])
        calls.append(f"  if (r < {cum}) {{ return http.request('{e['method']}', `${{BASE}}{path}`{', ' + body[2:] if body else ', null'}, "
                     f"{{ tags: {{ endpoint: '{e['method']} {e['path']}' }} }}); }}")
    return f"""import http from 'k6/http';
import {{ check }} from 'k6';

const BASE = __ENV.BASE_URL || 'http://localhost:8080';

export const options = {{
  scenarios: {{
    steady: {{
      executor: 'constant-arrival-rate',
      rate: {rps}, timeUnit: '1s', duration: '{dur}m',
      preAllocatedVUs: {max(10, rps // 4)}, maxVUs: {rps * 2},
    }},
  }},
  thresholds: {{
    http_req_duration: ['p(95)<{int(p['p95_ms'])}'],
    http_req_failed: ['rate<{p['err_pct'] / 100:g}'],
  }},
  summaryTrendStats: ['avg', 'p(50)', 'p(95)', 'p(99)', 'max'],
}};

export default function () {{
  const r = Math.random() * 100;
  const res = pick(r);
  check(res, {{ 'status is 2xx': (x) => x.status >= 200 && x.status < 300 }});
}}

function pick(r) {{
{chr(10).join(calls)}
}}

export function handleSummary(data) {{
  return {{ 'summary.json': JSON.stringify(data) }};
}}
"""


def ci_job(p: dict[str, Any]) -> str:
    return f"""performance:{p['service']}:
  stage: test
  image: {{ name: grafana/k6:latest, entrypoint: [""] }}
  variables:
    BASE_URL: $REVIEW_APP_URL
  script:
    - k6 run perf/{p['service']}.js
  artifacts:
    when: always
    paths: [summary.json]
  rules:
    - if: $CI_PIPELINE_SOURCE == "merge_request_event"
      changes: [src/**/*]
  allow_failure: false
"""


def lint(script: str, p: dict[str, Any]) -> list[dict[str, Any]]:
    out = [
        ("a p95 threshold equal to the SLO", f"p(95)<{int(p['p95_ms'])}" in script),
        ("an error-rate threshold equal to the SLO", f"rate<{p['err_pct'] / 100:g}" in script),
        ("an open-model arrival rate, not a fixed VU count", "constant-arrival-rate" in script and "vus:" not in script),
        ("a cap on VUs", "maxVUs" in script),
        ("every endpoint exercised and tagged", all(f"{e['method']} {e['path']}" in script for e in p["endpoints"])),
        ("a response check", "check(" in script),
        ("a machine-readable summary export", "handleSummary" in script),
    ]
    return [{"rule": r, "ok": ok} for r, ok in out]


def render(p: dict[str, Any]) -> dict[str, Any]:
    script = k6_script(p)
    return {"profile": p, "script": script, "ci": ci_job(p), "lint": lint(script, p)}


def from_model_json(text: str, source: str) -> dict[str, Any] | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        p = json.loads(m.group(0))
    except ValueError:
        return None
    return p if isinstance(p, dict) and not validate(p, source) else None

"""A small made-up FHIR R4 server with defects that can be switched on."""
import itertools
import re
import threading
import time
from collections import OrderedDict

TOKEN = "demo-token"
MRN = "urn:example:mrn"
CODES = {"4548-4": ("Hemoglobin A1c", "%"), "2345-7": ("Glucose", "mg/dL"), "8867-4": ("Heart rate", "/min")}
STATUSES = ("preliminary", "final", "amended")

DEFECTS = {
    "leak": "Search by patient also returns other patients' results",
    "paging": "The next page starts one record too late",
    "birthdate": "Birth dates come out as MM/DD/YYYY",
    "identifier": "The medical record number is gone from Patient",
    "rounding": "A written lab value is stored rounded",
    "nosubject": "A result with no patient is accepted",
    "notfound": "An unknown id answers 200 with an empty resource",
    "noauth": "Patient data is readable without a token",
    "slow": "Result search has become slow",
}

BUILDS = {
    "4.1": {"label": "4.1, in production", "defects": []},
    "4.2-rc1": {"label": "4.2 candidate 1", "defects": ["birthdate", "identifier", "paging", "rounding", "slow"]},
    "4.2-rc2": {"label": "4.2 candidate 2", "defects": ["leak", "notfound"]},
    "4.2-rc3": {"label": "4.2 candidate 3", "defects": []},
}

PATIENTS = {
    pid: {"resourceType": "Patient", "id": pid,
          "identifier": [{"system": MRN, "value": f"MRN-{1000 + n}"}],
          "name": [{"family": family, "given": [given]}], "gender": gender, "birthDate": born}
    for n, (pid, given, family, gender, born) in enumerate([
        ("p1", "Ada", "Testwell", "female", "1962-03-14"),
        ("p2", "Bo", "Sampleton", "male", "1987-11-02"),
        ("p3", "Cy", "Testwell", "other", "2015-07-30"),
        ("p4", "Dee", "Mockford", "female", "1949-01-09"),
    ])
}


def _observation(oid, pid, code, value):
    display, unit = CODES[code]
    subject = {"subject": {"reference": f"Patient/{pid}"}} if pid else {}
    return {"resourceType": "Observation", "id": oid, "status": "final", **subject,
            "code": {"coding": [{"system": "http://loinc.org", "code": code, "display": display}]},
            "valueQuantity": {"value": value, "unit": unit}}


SEEDED = [
    _observation(f"o{n}", pid, code, value)
    for n, (pid, code, value) in enumerate([
        ("p1", "4548-4", 7.2), ("p1", "2345-7", 141), ("p1", "8867-4", 72), ("p1", "4548-4", 6.9),
        ("p1", "2345-7", 118), ("p1", "8867-4", 80), ("p1", "4548-4", 6.5), ("p2", "2345-7", 92),
        ("p2", "8867-4", 64), ("p3", "8867-4", 101), ("p4", "4548-4", 8.1),
    ], start=1)
]

_written: "OrderedDict[str, dict]" = OrderedDict()
_ids = itertools.count(1)
_lock = threading.Lock()


def _outcome(status, code, text):
    return status, {}, {"resourceType": "OperationOutcome",
                        "issue": [{"severity": "error", "code": code, "diagnostics": text}]}


def _bundle(resources, total, next_url=None):
    body = {"resourceType": "Bundle", "type": "searchset", "total": total,
            "entry": [{"resource": r} for r in resources], "link": []}
    if next_url:
        body["link"].append({"relation": "next", "url": next_url})
    return 200, {}, body


def _patient(p, defects):
    p = dict(p)
    if "birthdate" in defects:
        y, m, d = p["birthDate"].split("-")
        p["birthDate"] = f"{m}/{d}/{y}"
    if "identifier" in defects:
        del p["identifier"]
    return p


def _int_param(query, name, default, low, high):
    try:
        return min(max(int(query.get(name, default)), low), high)
    except ValueError:
        return default


def _search_observations(query, defects):
    if "slow" in defects:
        time.sleep(0.35)
    pid = query.get("patient", "").removeprefix("Patient/")
    if not pid:
        return _outcome(400, "required", "parameter 'patient' is required")
    with _lock:
        rows = SEEDED + list(_written.values())
    if "leak" not in defects:
        rows = [o for o in rows if o.get("subject", {}).get("reference") == f"Patient/{pid}"]
    else:
        rows = sorted(rows, key=lambda o: o.get("subject", {}).get("reference") != f"Patient/{pid}")
    count = _int_param(query, "_count", 20, 1, 50)
    offset = _int_param(query, "_offset", 0, 0, 1000)
    page = rows[offset:offset + count]
    step = count + 1 if "paging" in defects else count
    nxt = None
    if offset + step < len(rows):
        nxt = f"Observation?patient={pid}&_count={count}&_offset={offset + step}"
    return _bundle(page, len(rows), nxt)


def _create_observation(body, defects):
    if not isinstance(body, dict) or body.get("resourceType") != "Observation":
        return _outcome(400, "invalid", "resourceType must be Observation")
    if body.get("status") not in STATUSES:
        return _outcome(400, "invalid", f"status must be one of {', '.join(STATUSES)}")
    try:
        code = body["code"]["coding"][0]["code"]
        assert code in CODES
    except (KeyError, IndexError, TypeError, AssertionError):
        return _outcome(400, "code-invalid", f"code must be one of {', '.join(CODES)}")
    value = body.get("valueQuantity", {})
    value = value.get("value") if isinstance(value, dict) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not -1e6 < value < 1e6:
        return _outcome(400, "value", "valueQuantity.value must be a number")
    subject = body.get("subject")
    ref = subject.get("reference") if isinstance(subject, dict) else None
    pid = ref.removeprefix("Patient/") if isinstance(ref, str) else None
    if pid not in PATIENTS:
        if "nosubject" not in defects or subject is not None:
            return _outcome(400, "required", "subject.reference must name an existing Patient")
        pid = None
    with _lock:
        oid = f"w{next(_ids)}"
        stored = _observation(oid, pid, code, round(value) if "rounding" in defects else value)
        stored["status"] = body["status"]
        _written[oid] = stored
        while len(_written) > 100:
            _written.popitem(last=False)
    return 201, {"Location": f"Observation/{oid}"}, stored


def handle(method, path, query=None, headers=None, body=None, defects=()):
    query, headers, defects = query or {}, {k.lower(): v for k, v in (headers or {}).items()}, set(defects)
    path = path.strip("/")
    if method == "GET" and path == "metadata":
        return 200, {}, {"resourceType": "CapabilityStatement", "status": "active", "fhirVersion": "4.0.1",
                         "rest": [{"mode": "server", "resource": [{"type": "Patient"}, {"type": "Observation"}]}]}
    open_read = "noauth" in defects and method == "GET"
    if not open_read and headers.get("authorization") != f"Bearer {TOKEN}":
        return _outcome(401, "login", "a bearer token is required")
    if method == "POST" and path == "Observation":
        return _create_observation(body, defects)
    if method != "GET":
        return _outcome(405, "not-supported", "method not supported")
    if path == "Observation":
        return _search_observations(query, defects)
    if path == "Patient":
        family = query.get("family", "").lower()
        found = [_patient(p, defects) for p in PATIENTS.values() if p["name"][0]["family"].lower().startswith(family)]
        return _bundle(found, len(found))
    m = re.fullmatch(r"(Patient|Observation)/([A-Za-z0-9.-]{1,64})", path)
    if m:
        kind, rid = m.groups()
        if kind == "Patient" and rid in PATIENTS:
            return 200, {}, _patient(PATIENTS[rid], defects)
        if kind == "Observation":
            with _lock:
                found = next((o for o in SEEDED if o["id"] == rid), _written.get(rid))
            if found:
                return 200, {}, found
        if "notfound" in defects:
            return 200, {}, {"resourceType": kind}
    return _outcome(404, "not-found", f"{path} was not found")

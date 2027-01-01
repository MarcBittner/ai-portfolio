"""One check: the chosen service, the visitor's change and the fixes taken."""

import threading

from . import changes as edits
from .beanstalk import SAMPLES, BrokenFile, load, read_files
from .runner import beanstalk_side, compare, eks_side, secret_store
from .translate import translate
from .validate import kubeconform, was_validated

NEW_PROPERTY = "Add a new environment property"
COMMON = {
    "health-redirect": "Point the health check at a page that redirects",
    "new-property": NEW_PROPERTY,
    "min-instances": "Change the minimum number of instances",
    "bad-indent": "Indent one line of a file wrongly",
}
SERVICES = {
    "loan-docs": {
        "title": "Loan document upload",
        "fixes": {"upload-limit": "Set the upload limit on the Ingress",
                  "preview-folder": "Mount the preview folder",
                  "scan-queue": "Create the scan queue in Terraform"},
        "changes": {"upload-50": "Raise the upload limit from 20 MB to 50 MB", **COMMON},
    },
    "payoff-quote": {
        "title": "Payoff quote API",
        "fixes": {"database": "Hand the database settings to the pod",
                  "time-zone": "Set the time zone on the pod",
                  "frame-header": "Add the header on the Ingress"},
        "changes": COMMON,
    },
    "rate-import": {
        "title": "Nightly rate import",
        "fixes": {"nightly-job": "Add a CronJob", "archive-folder": "Mount the archive folder",
                  "alert-topic": "Create the alert topic in Terraform"},
        "changes": COMMON,
    },
}
# One pair of copies at a time keeps the memory of a small host.
_one_at_a_time = threading.Lock()
WAIT = 40


class Busy(Exception):
    pass


def _line(result):
    b = result["eks"]
    return {
        "health": ("The new copy passes a health check the old one fails, so it gets traffic"
                   if b.get("healthy") else "The new copy fails its health check, so it is sent no traffic"),
        "large-upload": "A 12 MB closing document is refused",
        "preview": "A page preview fails: its folder does not exist",
        "scan": "An uploaded document never reaches the virus scan",
        "quote": "A payoff quote fails: the service has no database to ask",
        "payoff-date": "A quote asked in the Chicago evening is dated tomorrow",
        "quote-page": "The quote page can be put inside another website's frame",
        "night": "The overnight rate import never runs, so old rates stay",
        "rate-sheet": "A rate sheet sent by hand cannot be saved",
        "alert": "A failed import alerts nobody",
    }.get(result["id"], f"{result['title']}: the two copies answer differently")


def _validate_choices(service, fixes, changes):
    if service not in SERVICES:
        raise ValueError("unknown service")
    spec = SERVICES[service]
    if not set(fixes) <= set(spec["fixes"]) or not set(changes) <= set(spec["changes"]):
        raise ValueError("unknown fix or change")


def _prepare(service, fixes, changes):
    _validate_choices(service, fixes, changes)
    files = read_files(SAMPLES / service)
    for change in sorted(set(changes)):
        files = edits.apply(service, files, change)
    config = load(files)
    return files, config, translate(config, service, fixes)


def _edited(service, config, rows):
    """The table rows that read differently because of the visitor's change."""
    before = {(s.group, s.name): s.value for s in load(SAMPLES / service).settings}
    new = {(s.group, s.name) for s in config.settings if before.get((s.group, s.name)) != s.value}
    return [row["id"] for row in rows if (row["group"], row["name"]) in new]


def static_report(service, fixes=(), changes=()):
    """The table and the files, without running anything."""
    files, config, result = _prepare(service, fixes, changes)
    return {"rows": result.rows, "files": result.files,
            "inputs": {name: config.masked(text) for name, text in files.items()}}


def _problems(results):
    """One line per cause. A failing health check is listed under the setting that makes it fail."""
    causes = {}
    for r in results:
        if r["differs"]:
            cause = r["cause"]
            if cause == "health" and r["beanstalk"]["healthy"]:
                cause = next((o["cause"] for o in results if o["differs"] and o["id"] == "quote"), cause)
            r["cause"] = cause
            causes.setdefault(cause, []).append(r)
    problems = []
    for cause, found in causes.items():
        main = next((r for r in found if r["id"] != "health"), found[0])
        problems.append({"cause": cause, "line": _line(main), "request": main["id"]})
    return problems


def check(service, fixes=(), changes=()):
    fixes, changes = sorted(set(fixes)), sorted(set(changes))
    try:
        files, config, result = _prepare(service, fixes, changes)
    except BrokenFile as broken:
        return {
            "service": service, "fixes": fixes, "changes": changes, "rows": [], "files": {},
            "requests": [], "problems": [], "breaks": None, "inputs": {},
            "verdict": "Not checked: one file cannot be read",
            "error": {"file": broken.file, "line": broken.line, "problem": broken.problem},
        }
    if not _one_at_a_time.acquire(timeout=WAIT):
        raise Busy("Other visitors' checks are still running")
    try:
        results = compare(beanstalk_side(config, service),
                          eks_side(result.files, secret_store(config, service)), service)
    finally:
        _one_at_a_time.release()
    problems = _problems(results)
    for r in results:
        r["line"] = _line(r) if r["differs"] else None
    for p in problems:
        p["fix"] = p["cause"] if p["cause"] in SERVICES[service]["fixes"] else None
    count = len(problems)
    verdict = ("Ready: every request was answered the same" if not count else
               f"Not ready: {count} {'thing' if count == 1 else 'things'} would break")
    return {
        "service": service, "fixes": fixes, "changes": changes, "verdict": verdict, "breaks": count,
        "error": None, "problems": problems, "requests": results, "rows": result.rows,
        "files": result.files, "inputs": {n: config.masked(t) for n, t in files.items()},
        "edited": _edited(service, config, result.rows) if changes else [],
        "kubeconform": kubeconform(result.files),
        "terraform_validated": was_validated(result.files["infra/main.tf"]),
    }

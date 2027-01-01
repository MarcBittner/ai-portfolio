"""Made-up teams, images and digests. The registry and every name are invented."""

import hashlib

REGISTRY = "registry.corp.example"


def _digest(ref: str) -> str:
    return "sha256:" + hashlib.sha256(ref.encode()).hexdigest()


# What the made-up firm registry holds, by program name and tag.
CATALOG = {
    ref.rsplit("/", 1)[1]: f"{ref}@{_digest(ref)}"
    for ref in (
        f"{REGISTRY}/reports/report-builder:3.2",
        f"{REGISTRY}/payments/card-notify:1.8",
        f"{REGISTRY}/mirror/printd:2.1",
        f"{REGISTRY}/web/help-pages:5.0",
        f"{REGISTRY}/data/nightly-sync:0.9",
    )
}


def _form(**values: str) -> dict:
    empty = dict.fromkeys(("log_file", "log_setting", "folders", "ports", "rights", "passwords"), "")
    return {**empty, "read_only": "yes", "memory": "512m", "processes": "200", "user": "10001", **values}


SAMPLES = [
    {"id": "reports", "team": "Reports team", "program": "report-builder",
     "says": "Builds the daily report. It writes its log in its own folder.",
     "form": _form(name="report-builder", image=CATALOG["report-builder:3.2"], ports="8080:8080",
                   program_folder="/opt/report", log_file="/opt/report/report.log",
                   log_setting="REPORT_LOG", read_only="no")},
    {"id": "payments", "team": "Payments team", "program": "card-notify",
     "says": "Sends a message after a card payment.",
     "form": _form(name="card-notify", image=CATALOG["card-notify:1.8"], user="root", ports="443:8443",
                   program_folder="/opt/notify", passwords="SMTP_PASSWORD=Sunshine-42")},
    {"id": "warehouse", "team": "Warehouse team", "program": "label-printer",
     "says": "Prints parcel labels. The image comes from a public site.",
     "form": _form(name="label-printer", image="docker.io/example-labels/printd:2.1", ports="9100:9100",
                   program_folder="/opt/printd", folders="/var/spool/labels", rights="privileged")},
    {"id": "web", "team": "Web team", "program": "help-pages",
     "says": "Serves the help pages of an internal tool.",
     "form": _form(name="help-pages", image=CATALOG["help-pages:5.0"], ports="8081:8080",
                   program_folder="/srv/help", folders="/tmp")},
    {"id": "data", "team": "Data team", "program": "nightly-sync",
     "says": "Copies figures between two internal systems each night.",
     "form": _form(name="nightly-sync", image=CATALOG["nightly-sync:0.9"], program_folder="/opt/sync",
                   log_file="/var/lib/sync/sync.log", memory="", processes="")},
]

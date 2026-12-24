import copy
import json
from datetime import date, timedelta

import pytest

from wavegate import sample
from wavegate.estate import load
from wavegate.register import Register

TODAY = date(2027, 1, 4)  # a Monday; the sample cutover is Saturday 16 January


@pytest.fixture
def register():
    return Register.model_validate(sample.register(TODAY))


@pytest.fixture
def export():
    return lambda name: load(json.loads(sample.export_text(name)))


def day(offset):
    return TODAY + timedelta(days=offset)


PROJECT = "p1"


def sa(name):
    return f"{name}@{PROJECT}.iam.gserviceaccount.com"


def res(module, kind, label, /, **values):
    prefix = f"module.{module}." if module else ""
    return {"address": f"{prefix}{kind}.{label}", "mode": "managed", "type": kind, "name": label, "values": {"project": PROJECT, **values}}


def account(module):
    return res(module, "google_service_account", "sa", account_id=module, email=sa(module))


def service(module, ingress="INGRESS_TRAFFIC_INTERNAL_ONLY", image="reg/x@sha256:" + "a" * 64):
    return res(module, "google_cloud_run_v2_service", "svc", name=module, ingress=ingress, template=[{"service_account": sa(module), "containers": [{"image": image}]}])


def public(module):
    return res(module, "google_cloud_run_v2_service_iam_member", "public", name=module, role="roles/run.invoker", member="allUsers")


def bucket(module, label="restricted", **extra):
    base = {"name": f"{module}-data", "labels": {"data_class": label}, "uniform_bucket_level_access": True, "public_access_prevention": "enforced", "encryption": [{"default_kms_key_name": "k"}]}
    return res(module, "google_storage_bucket", "data", **(base | extra))


def can_read(module, target, name="read", role="roles/storage.objectViewer"):
    return res(module, "google_storage_bucket_iam_member", name, bucket=f"{target}-data", role=role, member=f"serviceAccount:{sa(module)}")


def guarded():
    return [
        res("", "google_project_iam_audit_config", "logs", service="allServices", audit_log_config=[{"log_type": "DATA_READ"}]),
        res(
            "",
            "google_access_context_manager_service_perimeter",
            "all",
            project=None,
            status=[{"resources": ["projects/1"], "restricted_services": ["storage.googleapis.com", "sqladmin.googleapis.com"]}],
        ),
    ]


def as_export(resources, kind="plan", unknown=None):
    modules = {}
    root = []
    for r in resources:
        if r["address"].startswith("module."):
            modules.setdefault(r["address"].split(".")[1], []).append(r)
        else:
            root.append(r)
    tree = {"root_module": {"resources": root, "child_modules": [{"address": f"module.{m}", "resources": rs} for m, rs in modules.items()]}}
    changes = [{"address": a, "change": {"after_unknown": u}} for a, u in (unknown or {}).items()]
    return copy.deepcopy({"format_version": "1.0", "planned_values" if kind == "plan" else "values": tree, "resource_changes": changes})


def reg(**parts):
    base = {
        "wave": "Test wave",
        "as_of": str(TODAY),
        "cutover": str(day(12)),
        "planned_cutover": str(day(12)),
        "next_wave": str(day(40)),
        "project_numbers": {PROJECT: "1"},
        "team": [{"discipline": d, "hours_per_week": 20} for d in ("Cloud", "Identity", "Network", "AppSec", "Architecture")],
        "workloads": [],
        "designs": [],
        "exceptions": [],
        "scans": [],
    }
    return Register.model_validate(base | parts)


def wl(name, cost=1000, needs=()):
    return {"name": name, "weekly_cost": cost, "needs": list(needs)}


def design(name, public=False, access=(), **extra):
    return {"workload": name, "approved": str(day(-20)), "public": public, "access": list(access), **extra}


def exception(eid, rule, address, approved=-10, expires=60, **extra):
    return {"id": eid, "rule": rule, "address": address, "reason": "r", "owner": "Director, test", "approved": str(day(approved)), "expires": str(day(expires)), **extra}

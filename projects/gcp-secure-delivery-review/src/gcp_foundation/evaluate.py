"""Offline eval: the seeded estate against its answer key, generated estates with injected faults
and near-miss negatives, and labelled Terraform plan snippets for the plan reviewer.
Run: python -m gcp_foundation.evaluate"""

from __future__ import annotations

import json
import random
import sys
from typing import Any

from . import advise, data, planreview

KINDS = ["open_ingress", "iam_overgrant", "sql_recovery", "pipeline_gaps", "tf_drift"]
SEED_KEY = {("open_ingress", "allow-pg-any"), ("iam_overgrant", "service-accounts"),
            ("sql_recovery", "pg-prod-core"), ("pipeline_gaps", "deploy-prod"), ("tf_drift", "platform-prod")}
GATE = {"precision": 0.95, "recall": 0.95, "converged": 0.9, "plans": 0.95}
LEAST = ["artifactregistry.repositories.uploadArtifacts", "run.services.update", "storage.objects.get",
         "cloudsql.instances.connect", "pubsub.topics.publish", "logging.logEntries.create",
         "secretmanager.versions.access", "container.pods.get"]


def _healthy(rng: random.Random) -> dict[str, Any]:
    env = data.seed_env()
    env["service_accounts"] = []
    for i in range(rng.randint(2, 4)):
        used = sorted(rng.sample(LEAST, rng.randint(2, 5)))
        from .sim import min_cover
        env["service_accounts"].append({"id": f"sa{i}", "project": f"p{i % 3}", "roles": min_cover(used)[0], "used": used})
    env["firewall"] = [{"id": "ssh-iap", "network": "vpc", "src": [data.IAP_RANGE], "ports": [22],
                        "legit_7d": {data.IAP_RANGE: 50}, "scan_7d": 0, "service_projects": 2},
                       {"id": "internal", "network": "vpc", "src": ["10.0.0.0/8"], "ports": [5432],
                        "legit_7d": {"10.0.0.0/8": 900}, "scan_7d": 0, "service_projects": 2}]
    env["sql"] = [{"id": "pg-ok", "phi": True, "storage_gb": rng.randint(50, 500), "backup_days": 14, "pitr": True,
                   "deletion_protection": True, "restore_test_days": rng.randint(1, 60)}]
    env["tf_states"] = [{"id": "st", "resources": 80, "locked": False, "drifted": []}]
    env["pipeline"].update(auth="wif", key_age_days=0, plan_approval=True, policy_check=True)
    return env


def _inject(env: dict[str, Any], rng: random.Random, kind: str, positive: bool) -> tuple[str, str] | None:
    if kind == "open_ingress":
        port = rng.choice([22, 5432, 3306])
        legit = {"198.51.100.0/24": rng.randint(50, 3000)} if rng.random() < 0.6 else {}
        if positive:
            env["firewall"].append({"id": "open-rule", "network": "vpc", "src": [data.OPEN], "ports": [port],
                                    "legit_7d": legit, "scan_7d": rng.randint(5, 500), "service_projects": 3})
            return kind, "open-rule"
        env["firewall"].append({"id": "web-rule", "network": "vpc",
                                "src": [data.OPEN] if rng.random() < 0.5 else ["203.0.113.0/24"],
                                "ports": [443] if rng.random() < 0.5 else [8080], "legit_7d": {}, "scan_7d": 0,
                                "service_projects": 3})
        return None
    if kind == "iam_overgrant":
        if positive:
            for i in range(rng.randint(1, 5)):
                used = sorted(rng.sample(LEAST, rng.randint(2, 5)))
                env["service_accounts"].append({"id": f"ed{i}", "project": f"p{i % 4}", "roles": ["roles/editor"], "used": used})
            return kind, "service-accounts"
        env["service_accounts"].append({"id": "viewer", "project": "p0", "roles": ["roles/run.developer"],
                                        "used": ["run.services.get"]})
        return None
    if kind == "sql_recovery":
        if positive:
            env["sql"].append({"id": "pg-gap", "phi": True, "storage_gb": rng.randint(50, 600),
                               "backup_days": rng.choice([3, 7, 14]), "pitr": rng.random() < 0.3,
                               "deletion_protection": rng.random() < 0.5, "restore_test_days": rng.choice([30, 150, 300])})
            i = env["sql"][-1]
            if i["backup_days"] >= 14 and i["pitr"] and i["deletion_protection"] and i["restore_test_days"] <= 90:
                i["pitr"] = False
            return kind, "pg-gap"
        env["sql"].append({"id": "pg-near", "phi": rng.random() < 0.5, "storage_gb": 100,
                           "backup_days": 7, "pitr": False, "deletion_protection": False, "restore_test_days": 400})
        if env["sql"][-1]["phi"]:
            env["sql"][-1].update(backup_days=14, pitr=True, deletion_protection=True, restore_test_days=90)
        return None
    if kind == "pipeline_gaps":
        if positive:
            p = env["pipeline"]
            p.update(auth="sa_key", key_age_days=rng.randint(100, 500))
            if rng.random() < 0.5:
                p["plan_approval"] = False
            if rng.random() < 0.5:
                p["policy_check"] = False
            return kind, "deploy-prod"
        env["pipeline"].update(auth="sa_key", key_age_days=rng.randint(20, 89))
        return None
    if positive:
        n = rng.randint(3, 25)
        reps = rng.randint(0, min(4, n))
        d = [{"addr": f"google_dns_record_set.r{i}", "action": "update"} for i in range(n - reps)]
        d += [{"addr": f"google_compute_disk.d{i}", "action": "replace"} for i in range(reps)]
        env["tf_states"].append({"id": "st-drift", "resources": 150, "locked": False, "drifted": d})
        return kind, "st-drift"
    return None


def generate(seed: int) -> tuple[dict[str, Any], set[tuple[str, str]]]:
    rng = random.Random(seed)
    env = _healthy(rng)
    key: set[tuple[str, str]] = set()
    for kind in KINDS:
        roll = rng.random()
        if roll < 0.45:
            hit = _inject(env, rng, kind, True)
            if hit:
                key.add(hit)
        elif roll < 0.85:
            _inject(env, rng, kind, False)
    return env, key


def _res(kind: str, name: str, action: str, body: list[str]) -> str:
    sign = {"will be created": "+", "will be updated in-place": "~", "must be replaced": "-/+",
            "will be destroyed": "-"}[action]
    return "\n".join([f"  # google_{kind}.{name} {action}", f'  {sign} resource "google_{kind}" "{name}" {{',
                      *[f"      {x}" for x in body], "    }"])


PLAN_POS = {
    "public_ingress": lambda r: _res("compute_firewall", "fw", "will be created",
                                     [f'+ source_ranges = ["{r.choice(["0.0.0.0/0", "0.0.0.0/0"])}"]', "+ allow { ports = [\"5432\"] }"]),
    "primitive_role": lambda r: _res("project_iam_member", "m", "will be created",
                                     [f'+ role   = "roles/{r.choice(["owner", "editor"])}"']),
    "stateful_replace": lambda r: _res(r.choice(["sql_database_instance", "compute_disk", "storage_bucket"]), "x",
                                       r.choice(["must be replaced", "will be destroyed"]), ["~ name = \"a\" -> \"b\" # forces replacement"]),
    "sa_key": lambda r: _res("service_account_key", "k", "will be created", ['+ service_account_id = "ci"']),
    "public_bucket": lambda r: _res("storage_bucket_iam_member", "pub", "will be created",
                                    [f'+ member = "{r.choice(["allUsers", "allAuthenticatedUsers"])}"']),
    "plaintext_secret": lambda r: _res("secret_manager_secret_version", "s", "will be created",
                                       ['+ secret_data = "prov-key-FAKE-0001"']),
    "unpinned_image": lambda r: _res("cloud_run_v2_service", "svc", "will be updated in-place",
                                     [f'~ image = "us-docker.pkg.dev/p/svc/app:{r.choice(["latest", "v2"])}"']),
}
PLAN_NEG = [
    lambda r: _res("compute_firewall", "fw", "will be created", [f'+ source_ranges = ["{r.choice(["10.128.0.0/9", "35.235.240.0/20"])}"]']),
    lambda r: _res("project_iam_member", "m", "will be created", [f'+ role = "roles/{r.choice(["viewer", "cloudsql.editor", "run.developer"])}"']),
    lambda r: _res("sql_database_instance", "x", "will be updated in-place", ['~ tier = "db-custom-2-8192" -> "db-custom-4-16384"']),
    lambda r: _res("compute_instance", "vm", "must be replaced", ['~ machine_type = "e2-small" -> "e2-medium" # forces replacement']),
    lambda r: _res("service_account", "sa", "will be created", ['+ account_id = "worker"']),
    lambda r: _res("storage_bucket", "b", "will be updated in-place", ['~ labels = { team = "data" }']),
    lambda r: _res("storage_bucket_iam_member", "grp", "will be created", ['+ member = "group:editors@example.com"']),
    lambda r: _res("secret_manager_secret_version", "s", "will be created", ["+ secret_data = (sensitive value)"]),
    lambda r: _res("cloud_run_v2_service", "svc", "will be updated in-place", ['~ image = "us-docker.pkg.dev/p/svc/app@sha256:ab12"']),
]


def plan_cases(n: int = 100) -> list[tuple[str, str, list[str]]]:
    rng = random.Random(23)
    out = []
    for i in range(n):
        parts, label = [], []
        for rule in rng.sample(list(PLAN_POS), rng.choice([0, 1, 1, 2])):
            parts.append(PLAN_POS[rule](rng))
            label.append(rule)
        parts += [rng.choice(PLAN_NEG)(rng) for _ in range(rng.randint(1, 3))]
        rng.shuffle(parts)
        out.append((f"plan-{i}", "\n".join(parts) + "\nPlan: 2 to add, 1 to change, 0 to destroy.", sorted(label)))
    return out


def run(n: int = 60) -> dict[str, Any]:
    cases = [("seeded", data.seed_env(), SEED_KEY)]
    cases += [(f"gen-{i}", *generate(i)) for i in range(n)]
    tp, fp, fn = (dict.fromkeys(KINDS, 0) for _ in range(3))
    misses: list[dict[str, Any]] = []
    converged = 0
    for name, env, key in cases:
        got = {(f["kind"], f["target"]) for f in advise.findings(env)}
        for k in KINDS:
            e = {x for x in key if x[0] == k}
            g = {x for x in got if x[0] == k}
            tp[k] += len(e & g)
            fp[k] += len(g - e)
            fn[k] += len(e - g)
        if got != key:
            misses.append({"case": name, "missed": sorted(key - got), "extra": sorted(got - key)})
        end, _ = advise.converge(env)
        converged += not advise.findings(end)
    per = {}
    for k in KINDS:
        p = tp[k] / (tp[k] + fp[k]) if tp[k] + fp[k] else 1.0
        r = tp[k] / (tp[k] + fn[k]) if tp[k] + fn[k] else 1.0
        per[k] = {"tp": tp[k], "fp": fp[k], "fn": fn[k], "precision": round(p, 3), "recall": round(r, 3)}
    pcases = plan_cases()
    right, wrong = 0, []
    for name, plan, label in pcases:
        got_r = planreview.review(plan)["rules"]
        right += got_r == label
        if got_r != label:
            wrong.append({"case": name, "expected": label, "got": got_r})
    acc = round(right / len(pcases), 3)
    conv = round(converged / len(cases), 3)
    ok = all(v["precision"] >= GATE["precision"] and v["recall"] >= GATE["recall"] for v in per.values())
    ok = ok and conv >= GATE["converged"] and acc >= GATE["plans"]
    return {"cases": len(cases), "per_class": per, "converged": conv,
            "plans": {"cases": len(pcases), "correct": right, "accuracy": acc, "wrong": wrong[:5]},
            "gate": GATE, "passed": ok, "misses": misses[:10],
            "note": "Estates and plans are generated by code written alongside the detectors: a regression guard, not a benchmark."}


def main() -> int:
    r = run()
    print(json.dumps(r, indent=2))
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())

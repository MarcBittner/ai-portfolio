"""Release gates over made-up data. The view is a pure replay of the visitor's actions."""

from __future__ import annotations

import copy
import hashlib
import json

STAGES = [
    {"id": "dev", "name": "Development"},
    {"id": "staging", "name": "Staging"},
    {"id": "commercial", "name": "Commercial production"},
    {"id": "gov", "name": "Government region production"},
]
AUTHOR = "dev.rivera"
APPROVERS = [AUTHOR, "lead.okafor", "sec.haddad"]

GOOD_DIGEST = "sha256:9f2c41d07a"
APPLIED = ["V41", "V42"]

START = {
    "chart": "case-hub 4.7.0",
    "digest": {"tested": GOOD_DIGEST, "commercial": GOOD_DIGEST, "gov": "sha256:b77e0c915d"},
    "signed": False,
    "sbom": True,
    "findings": [
        {"id": "DEMO-CVE-0007", "package": "xml-parser 2.1", "severity": "high", "fixed_in": "2.4", "poam_days": None},
        {"id": "DEMO-CVE-0012", "package": "http-client 1.8", "severity": "medium", "fixed_in": "1.9", "poam_days": None},
    ],
    "migrations": [
        {"version": "V43", "sql": "ALTER TABLE indicator ADD COLUMN source_marking text;"},
        {"version": "V44", "sql": "ALTER TABLE indicator DROP COLUMN legacy_score;"},
    ],
    "secrets": {"DB_PASSWORD": "correct-horse-demo", "FEED_API_KEY": "secretsmanager:case-hub/gov/feed"},
    "model": {"provider": "public vendor API", "region": "us-east-1"},
    "live_drift": True,
}

FIXES = {
    "digest": "Deploy the digest that staging tested",
    "sign": "Sign the image in the pipeline",
    "patch": "Upgrade xml-parser to 2.4 and rebuild",
    "poam": "Open a POA&M item, due in 30 days",
    "contract": "Move the column drop to a later release",
    "secret": "Replace the password with a secret reference",
    "model": "Use the model endpoint inside the government region",
    "sync": "Revert the hand edit and sync from Git",
}


def apply_fix(release: dict, fix: str) -> None:
    if fix == "digest":
        release["digest"]["gov"] = release["digest"]["tested"]
    elif fix == "sign":
        release["signed"] = True
    elif fix == "patch":
        release["findings"] = [f for f in release["findings"] if f["id"] != "DEMO-CVE-0007"]
    elif fix == "poam":
        for f in release["findings"]:
            if f["severity"] == "high":
                f["poam_days"] = 30
    elif fix == "contract":
        release["migrations"] = [m for m in release["migrations"] if "DROP " not in m["sql"].upper()]
    elif fix == "secret":
        release["secrets"]["DB_PASSWORD"] = "secretsmanager:case-hub/gov/db"
    elif fix == "model":
        release["model"] = {"provider": "Bedrock endpoint", "region": "us-gov-west-1"}
    elif fix == "sync":
        release["live_drift"] = False


def gates(release: dict, target: str, approver: str | None) -> list[dict]:
    """Every gate for one target stage, in the order shown."""
    out: list[dict] = []

    def gate(key, title, control, problem, fixes=()):
        out.append({"key": key, "title": title, "control": control, "ok": not problem,
                    "detail": problem or "passes", "fixes": list(fixes) if problem else []})

    production = target in ("commercial", "gov")
    gov = target == "gov"
    if production:
        got, want = release["digest"][target], release["digest"]["tested"]
        gate("artifact", "Same image that staging tested", "CM-3",
             got != want and f"would deploy {got}, staging tested {want}", ["digest"])
    if target != "dev":
        unsigned = not release["signed"]
        gate("signature", "Image signed, SBOM attached", "SR-4",
             (unsigned or not release["sbom"]) and ("image has no signature" if unsigned else "no SBOM"), ["sign"])
    if production:
        bad = [f for f in release["findings"]
               if f["severity"] == "critical"
               or (f["severity"] == "high" and not (gov and f["poam_days"] and f["poam_days"] <= 30))]
        gate("vulnerabilities", "No open high or critical finding" if not gov else "High findings fixed or on a POA&M",
             "RA-5, SI-2", bad and ", ".join(f"{f['id']} ({f['severity']}) in {f['package']}" for f in bad),
             ["patch", "poam"] if gov else ["patch"])
    drops = [m["version"] for m in release["migrations"] if "DROP " in m["sql"].upper()]
    numbers = [int(v[1:]) for v in APPLIED] + [int(m["version"][1:]) for m in release["migrations"]]
    in_order = numbers == list(range(numbers[0], numbers[0] + len(numbers)))
    gate("migrations", "Migrations in order and safe to roll back", "CM-3",
         (drops and f"{', '.join(drops)} drops a column the running version still reads")
         or (not in_order and "version numbers have a gap"), ["contract"])
    if production:
        literal = [k for k, v in release["secrets"].items() if not v.startswith("secretsmanager:")]
        gate("secrets", "Secrets passed by reference", "IA-5",
             literal and f"{', '.join(literal)} is written into the values file", ["secret"])
    if gov:
        model = release["model"]
        gate("model", "AI model stays inside the boundary", "SC-7, SA-9",
             not model["region"].startswith("us-gov-")
             and f"the summary feature calls a {model['provider']} in {model['region']}", ["model"])
        gate("drift", "Cluster matches Git", "CM-6",
             release["live_drift"] and "someone raised replicas by hand: live 5, Git 3", ["sync"])
    if production:
        gate("approval", "Approved by a second person", "AC-5, CM-5",
             (approver is None and "nobody has approved this stage")
             or (approver == AUTHOR and f"{AUTHOR} wrote the change and cannot approve it"))
    return out


def gitops(release: dict, stage: str) -> str:
    """The Helm values an Argo CD application would read for the stage."""
    digest = release["digest"].get(stage, release["digest"]["tested"])
    lines = [f"# envs/{stage}/values.yaml  ({release['chart']})", "image:", f"  digest: {digest}",
             f"replicas: {3 if stage in ('commercial', 'gov') else 1}", "env:"]
    lines += [f"  {k}: {v if v.startswith('secretsmanager:') else '(literal value, hidden)'}"
              for k, v in release["secrets"].items()]
    lines += ["summaryModel:", f"  provider: {release['model']['provider']}", f"  region: {release['model']['region']}"]
    lines += ["flyway:", f"  target: {release['migrations'][-1]['version']}"]
    return "\n".join(lines)


def chain(events: list[str]) -> list[dict]:
    previous, out = "0" * 12, []
    for n, text in enumerate(events, 1):
        digest = hashlib.sha256(json.dumps([previous, n, text]).encode()).hexdigest()[:12]
        out.append({"n": n, "event": text, "previous": previous, "hash": digest})
        previous = digest
    return out


def verify(records: list[dict]) -> int | None:
    """Number of the first record that no longer matches its hash, or None."""
    expected = chain([r["event"] for r in records])
    for have, want in zip(records, expected, strict=True):
        if (have["previous"], have["hash"]) != (want["previous"], want["hash"]):
            return have["n"]
    return None


def replay(actions: list[dict]) -> dict:
    release = copy.deepcopy(START)
    reached = 0
    approvals: dict[str, str] = {}
    events = [f"{AUTHOR} merged release {release['chart']}; pipeline deployed it to Development"]
    message = ""
    for action in actions:
        kind, value = action.get("type"), action.get("value")
        target = STAGES[min(reached + 1, len(STAGES) - 1)]
        done = reached == len(STAGES) - 1
        if kind == "fix" and value in FIXES and not done:
            apply_fix(release, value)
            events.append(f"change to the release: {FIXES[value].lower()}")
            message = f"Applied: {FIXES[value]}."
        elif kind == "approve" and value in APPROVERS and not done:
            approvals[target["id"]] = value
            events.append(f"{value} approved promotion to {target['name']}")
            message = f"{value} approved."
        elif kind == "promote" and not done:
            failed = [g for g in gates(release, target["id"], approvals.get(target["id"])) if not g["ok"]]
            if failed:
                events.append(f"promotion to {target['name']} refused: {', '.join(g['key'] for g in failed)}")
                message = f"Refused: {len(failed)} gate{'s' if len(failed) > 1 else ''} failed."
            else:
                reached += 1
                events.append(f"promoted to {target['name']} by the pipeline")
                message = f"Promoted to {target['name']}."
    done = reached == len(STAGES) - 1
    target = STAGES[min(reached + 1, len(STAGES) - 1)]
    return {
        "chart": release["chart"],
        "author": AUTHOR,
        "approvers": APPROVERS,
        "stages": [{**s, "state": "done" if i <= reached else "next" if i == reached + 1 else "waiting"}
                   for i, s in enumerate(STAGES)],
        "target": None if done else target,
        "gates": [] if done else gates(release, target["id"], approvals.get(target["id"])),
        "fix_labels": FIXES,
        "migrations": release["migrations"],
        "gitops": gitops(release, target["id"]),
        "log": chain(events),
        "message": message,
    }


def evidence(actions: list[dict]) -> str:
    view = replay(actions)
    lines = [f"Release evidence: {view['chart']} (made-up demo data)", "", "Stages:"]
    lines += [f"  {s['name']}: {'deployed' if s['state'] == 'done' else 'not deployed'}" for s in view["stages"]]
    lines += ["", "Change record (each line carries the hash of the line before it):"]
    lines += [f"  {r['n']:>2}  {r['hash']}  {r['event']}" for r in view["log"]]
    broken = verify(view["log"])
    lines += ["", "Chain check: " + ("intact" if broken is None else f"broken at record {broken}")]
    return "\n".join(lines)

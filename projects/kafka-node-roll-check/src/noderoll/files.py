"""Writes the files that carry out a cleared roll."""
import json
import math
import shlex
from pathlib import Path

from .model import Cluster, Params
from .roll import NEW_PDB, Rehearsal, topic_fixes

GATE = Path(__file__).parent / "gate.sh"


def roll_files(cluster: Cluster, params: Params, levers: frozenset[str]) -> dict[str, str]:
    out = {".github/workflows/roll-brokers.yml": _workflow(cluster, params, levers)}
    if "wait_isr" in levers:
        out["gate.sh"] = GATE.read_text()
    if levers & {"wait_isr", "add_pdb"} and any(not b.pdbs for b in cluster.brokers):
        out["kafka-pdb.yaml"] = _pdb(cluster)
    if "fix_topics" in levers:
        out |= _topics(cluster)
    edits = [f"  update_config {{\n    max_unavailable = 1  # was {g.max_unavailable}\n  }}"
             for g in cluster.groups[:1] if "one_node" in levers]
    if "no_force" in levers:
        edits.append("  force_update_version = false")
    if edits:
        names = ", ".join(g.name for g in cluster.groups)
        out["node-group-edit.tf.txt"] = f"# Change this in the resource of {names}, then plan again.\n" + "\n".join(edits) + "\n"
    return out


def _workflow(cluster: Cluster, params: Params, levers: frozenset[str]) -> str:
    gated, serial = "wait_isr" in levers, "serial" in levers
    roll, _, _ = Rehearsal(cluster, params, levers).rehearse()
    longest = max((end - roll.group_start[g] for g, end in roll.group_end.items()), default=0)
    minutes = min(360, 30 + math.ceil(1.5 * longest / 60))
    pdb = next((b.pdbs[0] for b in cluster.brokers if b.pdbs), NEW_PDB)
    repair = "fix_topics" in levers and any(old != new for old, new in topic_fixes(cluster))
    lines = [
        "# Made by the Kafka node roll check. Set the variables KAFKA_BOOTSTRAP, ROLL_ROLE_ARN and AWS_REGION",
        "# and the runner label before use. Put gate.sh, if you have it, beside your Terraform files.",
        *(["# Run fix-topics.sh once, and wait until it ends, before you start this workflow."] if repair else []),
        "name: roll-brokers",
        "on: workflow_dispatch",
        "concurrency:",
        "  group: roll-brokers",
        "  cancel-in-progress: false",
        "permissions:",
        "  contents: read",
        "  id-token: write",
        "jobs:",
        "  roll:",
        "    runs-on: [self-hosted]  # must reach the brokers and the cluster, with kubectl and kafka-topics.sh installed",
        "    environment: production",
        f"    timeout-minutes: {minutes}",
    ]
    if serial:
        lines += ["    strategy:", "      max-parallel: 1", "      fail-fast: true", "      matrix:", "        target:"]
        lines += [f"          - {_literal(g.address)}" for g in cluster.groups]
    lines += ["    env:", "      BOOTSTRAP: ${{ vars.KAFKA_BOOTSTRAP }}"]
    if gated:
        lines += [f"      NAMESPACE: {_literal(cluster.namespace)}", f"      PDB: {_literal(pdb)}"]
    if serial:
        lines.append("      TARGET: ${{ matrix.target }}")
    target = ' -target="$TARGET"' if serial else ""
    lines += [
        "    steps:",
        "      - uses: actions/checkout@v4",
        "      - uses: aws-actions/configure-aws-credentials@v4",
        "        with:",
        "          role-to-assume: ${{ vars.ROLL_ROLE_ARN }}",
        "          aws-region: ${{ vars.AWS_REGION }}",
        f"          role-duration-seconds: {max(3600, minutes * 60)}  # the role must allow a session this long",
        "      - run: terraform init -input=false",
    ]
    if gated:
        lines.append("      - run: bash gate.sh wait")
    lines += [f"      - run: terraform plan -input=false{target} -out=one.tfplan",
              f"      - run: {'bash gate.sh hold -- ' if gated else ''}terraform apply -input=false one.tfplan"]
    return "\n".join(lines) + "\n"


def _literal(text: str) -> str:
    """A YAML string that GitHub does not read as an expression."""
    return json.dumps(text.replace("${{", "$ {{"))


def _pdb(cluster: Cluster) -> str:
    labels = "\n".join(f"      {json.dumps(k)}: {json.dumps(v)}" for k, v in cluster.selector.items())
    return (f"apiVersion: policy/v1\nkind: PodDisruptionBudget\nmetadata:\n  name: {NEW_PDB}\n"
            f"  namespace: {json.dumps(cluster.namespace)}\nspec:\n  maxUnavailable: 1\n  selector:\n    matchLabels:\n{labels}\n")


def _topics(cluster: Cluster) -> dict[str, str]:
    changed = [(old, new) for old, new in topic_fixes(cluster) if old != new]
    moved = [new for old, new in changed if old.replicas != new.replicas]
    minimum = {new.topic: new.min_isr for old, new in changed if old.min_isr != new.min_isr}
    if not changed:
        return {}
    script = ["#!/usr/bin/env bash", "# Run this before the roll, and wait until it ends.", "set -euo pipefail",
              ': "${BOOTSTRAP:?set BOOTSTRAP to host:port of a broker}"']
    out = {}
    if moved:
        parts = [{"topic": p.topic, "partition": p.index, "replicas": list(p.replicas)} for p in moved]
        out["reassign.json"] = json.dumps({"version": 1, "partitions": parts}, indent=1) + "\n"
        tool = 'kafka-reassign-partitions.sh --bootstrap-server "$BOOTSTRAP" --reassignment-json-file reassign.json'
        script += [f"{tool} --execute --throttle 50000000",
                   "# --verify also removes the throttle once every copy is in place.",
                   f'while state=$({tool} --verify); printf "%s\\n" "$state"; grep -q "still in progress" <<<"$state"; do sleep 10; done']
    for topic, n in minimum.items():
        script.append(f'kafka-configs.sh --bootstrap-server "$BOOTSTRAP" --entity-type topics --entity-name {shlex.quote(topic)} '
                      f"--alter --add-config min.insync.replicas={n}")
    out["fix-topics.sh"] = "\n".join(script) + "\n"
    return out

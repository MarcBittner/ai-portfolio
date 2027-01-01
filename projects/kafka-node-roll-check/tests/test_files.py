import json
from dataclasses import replace
from pathlib import Path

import yaml

from noderoll.files import roll_files
from noderoll.model import Params
from noderoll.read import read

SAMPLES = Path(__file__).parents[1] / "src/noderoll/samples"
FIX = frozenset(["wait_isr", "serial", "fix_topics"])


def sample():
    return read(*((SAMPLES / f).read_text() for f in ("plan-ami.json", "cluster.json", "topics.txt", "rates.json")))


def test_the_workflow_rolls_one_group_per_job_behind_the_gate():
    files = roll_files(sample(), Params(), FIX)
    job = yaml.safe_load(files[".github/workflows/roll-brokers.yml"])["jobs"]["roll"]
    assert job["strategy"]["max-parallel"] == 1 and job["strategy"]["fail-fast"] is True
    assert job["strategy"]["matrix"]["target"] == [f'aws_eks_node_group.kafka["1{z}"]' for z in "abc"]
    runs = [s["run"] for s in job["steps"] if "run" in s]
    assert runs.index("bash gate.sh wait") < next(i for i, r in enumerate(runs) if r.startswith("bash gate.sh hold -- terraform apply"))
    # A browser saves gate.sh without its execute bit, so bash is called by name.
    assert not any("./gate.sh" in r for r in runs)
    assert "Run fix-topics.sh" in files[".github/workflows/roll-brokers.yml"]
    assert files["gate.sh"] == (SAMPLES.parent / "gate.sh").read_text()


def test_without_the_serial_rule_one_job_applies_the_whole_plan():
    job = yaml.safe_load(roll_files(sample(), Params(), frozenset())[".github/workflows/roll-brokers.yml"])["jobs"]["roll"]
    assert "strategy" not in job
    assert not any("gate.sh" in s.get("run", "") or "-target" in s.get("run", "") for s in job["steps"])


def test_a_strange_address_stays_data():
    c = sample()
    c.groups = [replace(c.groups[0], address='x["$(touch /tmp/a)"]\n      - evil: "${{ secrets.X }}"')]
    doc = yaml.safe_load(roll_files(c, Params(), FIX)[".github/workflows/roll-brokers.yml"])
    job = doc["jobs"]["roll"]
    assert len(job["strategy"]["matrix"]["target"]) == 1
    assert "${{" not in job["strategy"]["matrix"]["target"][0]
    assert not any("matrix." in s.get("run", "") or "touch" in s.get("run", "") for s in job["steps"])


def test_the_reassignment_adds_one_copy_in_the_missing_zone():
    c = sample()
    plan = json.loads(roll_files(c, Params(), FIX)["reassign.json"])
    zone = {b.id: b.zone for b in c.brokers}
    old = {(p.topic, p.index): p.replicas for p in c.partitions}
    assert {p["topic"] for p in plan["partitions"]} == {"export.jobs"} and len(plan["partitions"]) == 6
    for p in plan["partitions"]:
        assert tuple(p["replicas"][:2]) == old[p["topic"], p["partition"]]
        assert len({zone[r] for r in p["replicas"]}) == 3


def test_three_copies_that_need_three_get_a_lower_minimum_and_no_new_copy():
    c = sample()
    c.partitions = [replace(p, min_isr=3) if p.topic == "audit.log" else p for p in c.partitions if p.topic != "export.jobs"]
    files = roll_files(c, Params(), FIX)
    assert "reassign.json" not in files
    assert "--entity-name audit.log --alter --add-config min.insync.replicas=2" in files["fix-topics.sh"]


def test_a_missing_budget_is_written_out():
    c = sample()
    c.brokers = [replace(b, pdbs=()) for b in c.brokers]
    c.pdbs = []
    pdb = yaml.safe_load(roll_files(c, Params(), FIX)["kafka-pdb.yaml"])
    assert pdb["spec"] == {"maxUnavailable": 1, "selector": {"matchLabels": {"app": "kafka"}}}
    assert pdb["metadata"] == {"name": "kafka-brokers", "namespace": "kafka"}

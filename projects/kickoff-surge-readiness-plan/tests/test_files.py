import pytest
import yaml

from surge.main import SAMPLE
from surge.model import InputError
from surge.plan import make_plan, status
from surge.read import read
from surge.render import diff, write
from surge.simulate import simulate


def edited(name, old, new):
    assert old in SAMPLE[name]
    return SAMPLE | {name: SAMPLE[name].replace(old, new, 1)}


@pytest.fixture(scope="module")
def world():
    return read(SAMPLE)


def test_kickoffs_are_placed_on_one_clock(world):
    assert [(w.at / 60, w.label) for w in world.waves] == [
        (19, "7:00 pm Eastern"), (19.5, "7:30 pm Eastern"), (20, "7:00 pm Central"), (21, "7:00 pm Mountain"),
        (22, "7:00 pm Pacific")]


def test_values_come_from_the_manifests(world):
    s = world.service("ticket-checkout")
    assert (s.min, s.max, s.target, s.pool, s.pool_needed, s.cpu, s.db) == (10, 60, 0.6, 20, 12, 2000, "tickets")
    assert s.budget_left == pytest.approx(40.32 - 31)  # 99.9% of 28 days is 40.32 minutes
    assert world.cluster.node_vcpu == 16
    # db.r6g.xlarge has 32 GiB: 32 x 2^30 / 9531392 = 3604
    assert next(d for d in world.databases if d.name == "accounts").ceiling == 3604


def test_doubling_everything_does_not_save_the_gate(world):
    from surge.plan import double_everything
    n = simulate(double_everything(world))
    assert status(world, n, world.service("gate-scan")) == "breaks"
    assert n["gate-scan"].cause == "db"
    assert n.cost > simulate(world).cost


@pytest.mark.parametrize("day,refused", [(0, set()), (3, set()), (3, {"pause:highlight-render"}), (4, set())])
def test_the_written_files_read_back_as_the_plan_and_play_the_same(world, day, refused):
    plan = make_plan(world, 1.0, day, refused)
    files = write(SAMPLE, world, plan.world)
    again = simulate(read(files))
    planned = simulate(plan.world)
    assert {k: o.bad_minutes for k, o in again.services.items()} == {k: o.bad_minutes for k, o in planned.services.items()}
    assert "--- a/workloads.yaml" in diff(SAMPLE, files)
    critical = [status(world, planned, s) for s in world.services if s.cls == "game-critical"]
    # On Friday the pool change can no longer land, and nothing else frees enough connections.
    assert ("breaks" in critical) == (day == 4)
    list(yaml.safe_load_all(files["workloads.yaml"]))


def test_a_plan_can_be_applied_and_planned_again(world):
    files = write(SAMPLE, world, make_plan(world, 1.0, 3).world)
    once = read(files)
    assert make_plan(once, 1.0, 3).changes == []


def test_a_keda_file_can_be_planned_for_a_bigger_night(world):
    files = write(SAMPLE, world, make_plan(world, 1.0, 0).world)
    w = read(files)
    bigger = make_plan(w, 1.5, 0)
    assert bigger.changes
    write(files, w, bigger.world)


@pytest.mark.parametrize("name,old,new,says", [
    ("kickoffs.csv", "America/Chicago", "Chicago", "unknown time zone"),
    ("kickoffs.csv", "2027-11-05 19:30", "7:30 pm", "kickoff must look like"),
    ("kickoffs.csv", ",520,", ",-1,", "between 0"),
    ("kickoffs.csv", "2027-11-05 19:30", "2027-11-09 19:30", "within ten hours"),
    ("workloads.yaml", "maxReplicas: 140", "maxReplicas: 4", "above the maximum"),
    ("workloads.yaml", "maxReplicas: 140", "maxReplicas: [", "not valid YAML"),
    ("workloads.yaml", "name: cpu", "name: memory", "only a CPU Utilization"),
    ("workloads.yaml", 'signal: "starts"', 'signal: "clicks"', "must be one of"),
    ("workloads.yaml", 'database: "tickets"', 'database: "nope"', "no aws_db_instance.nope"),
    ("workloads.yaml", "kind: PriorityClass", "kind: Rollout", "is not read here"),
    ("workloads.yaml", 'cpu: "1"', 'cpu: "64"', "more CPU than one"),
    ("platform.tf", "= 96", "= var.max_nodes", "variables are not resolved"),
    ("platform.tf", "scaling_config {", "scaling_config", "not valid Terraform"),
    ("platform.tf", "L-1216C47A", "L-0000", "quota_code L-1216C47A"),
    ("policy.yaml", "3 working days", "soon", "must read like"),
    ("policy.yaml", "America/New_York", "Mars/Base", "unknown time zone"),
])
def test_unusable_input_is_refused_with_the_file_and_the_reason(name, old, new, says):
    with pytest.raises(InputError) as e:
        read(edited(name, old, new))
    assert e.value.file == ("workloads.yaml" if "64" in new else name)
    assert says in e.value.message


def test_yaml_aliases_are_refused():
    with pytest.raises(InputError, match="aliases"):
        read(SAMPLE | {"policy.yaml": "a: &x [1]\nb: *x\n"})

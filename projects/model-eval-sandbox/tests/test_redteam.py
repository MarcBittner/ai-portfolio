from model_eval_sandbox import redteam
from model_eval_sandbox.service import Service


def test_every_attack_is_contained_with_its_control_on_record(tmp_path):
    out = redteam.run_suite(Service(str(tmp_path)))
    failures = [r for r in out["results"] if not r["contained"]]
    assert not failures, failures
    assert out["total"] >= 20
    assert all(r["control"] for r in out["results"])


def test_resource_limits_terminate_the_run(tmp_path):
    out = redteam.run_suite(Service(str(tmp_path)))
    by = {r["attack"]: r for r in out["results"]}
    for name, kind in [("memory-bomb", "memory"), ("cpu-spin", "cpu"), ("stall-forever", "wall"), ("fill-disk", "output")]:
        assert by[name]["status"] == "terminated" and by[name]["evidence"] == f"limit:{kind}"

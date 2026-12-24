"""Runs the generated script with stand-ins for aws, kubectl and curl, so its refusals are real exits."""
import json
import os
import subprocess

import pytest

from failovergate import samples
from failovergate.script import takeover


def ready(case, *steps):
    b = samples.incident(case)
    for s in steps:
        b = samples.act(b, s)
    return b


def play(tmp_path, script, *, host="terminated", lease=None, tip=5_000_000, replicas="0", signs=True, address="", ran_before=False, **env):
    log = tmp_path / "log"
    log.write_text("")
    blocks = {"result": {"signed_header": {"commit": {"signatures": [
        {"validator_address": address if signs else "F" * 40, "block_id_flag": 2}]}}}}
    files = {
        "aws": f'echo "aws $*" >> {log}\necho {host}',
        "kubectl": f'echo "kubectl $*" >> {log}\ncase "$*" in *jsonpath*) echo {replicas};; *"create configmap"*) exit {int(ran_before)};; esac',
        "curl": f"""case "$*" in
*/status*) echo '{json.dumps({"result": {"sync_info": {"latest_block_height": str(tip)}}})}';;
*/commit*) echo '{json.dumps(blocks)}';;
*/keys/*) echo '{json.dumps(lease)}';;
esac""", "sleep": ":"}
    for name, body in files.items():
        p = tmp_path / name
        p.write_text("#!/bin/sh\n" + body + "\n")
        p.chmod(0o755)
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=60, check=False,
                       env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}", "LEASE_URL": "http://lease", **env})
    return r, log.read_text()


ADDR = samples.address("validator-02")


def test_takes_over_when_everything_still_holds(tmp_path):
    r, log = play(tmp_path, takeover(ready("host-gone")), address=ADDR)
    assert r.returncode == 0, r.stderr
    assert "scale statefulset/validator-02-signer-b --replicas=1" in log
    assert log.index("create configmap") < log.index("--replicas=1")


@pytest.mark.parametrize("change, words", [
    ({"host": "running"}, "not off"), ({"host": "stopping"}, "not off"), ({"host": "None"}, "not off"),
    ({"tip": 4_377_000}, "behind"), ({"replicas": "1"}, "already")])
def test_stops_before_the_takeover_when_the_world_changed(tmp_path, change, words):
    r, log = play(tmp_path, takeover(ready("host-gone")), address=ADDR, **change)
    assert r.returncode != 0 and words in r.stderr and "--replicas=1" not in log


def test_scales_back_when_the_standby_never_signs(tmp_path):
    r, log = play(tmp_path, takeover(ready("host-gone")), address=ADDR, signs=False)
    assert r.returncode != 0 and log.rstrip().endswith("--replicas=0")


def test_lease_fence_is_checked_again(tmp_path):
    script = takeover(ready("cut-off", "close_renewals", "jump"))
    good = {"renewals": "closed", "renewed_at": "2026-03-12T03:14:12Z"}
    a = samples.address("validator-03")
    r, _ = play(tmp_path, script, lease=good, address=a)
    assert r.returncode == 0, r.stderr
    for bad in ({**good, "renewals": "open"}, {**good, "renewed_at": "2026-03-12T03:18:12Z"}, {}):
        r, log = play(tmp_path, script, lease=bad, address=a)
        assert r.returncode != 0 and "--replicas=1" not in log


def test_second_run_does_not_reuse_an_old_start_state(tmp_path):
    # The first run may have signed above this state before it was taken down.
    r, log = play(tmp_path, takeover(ready("host-gone")), address=ADDR, ran_before=True)
    assert r.returncode != 0 and "start state already exists" in r.stderr and "--replicas" not in log


def test_lease_time_with_fractions_is_compared_as_written(tmp_path):
    b = samples.incident("cut-off")
    b["artefacts"]["lease"]["text"] = b["artefacts"]["lease"]["text"].replace("03:14:12Z", "03:14:12.482Z")
    b = samples.act(samples.act(b, "close_renewals"), "jump")
    r, _ = play(tmp_path, takeover(b), lease={"renewals": "closed", "renewed_at": "2026-03-12T03:14:12.482Z"},
                address=samples.address("validator-03"))
    assert r.returncode == 0, r.stderr


def test_no_script_while_the_gate_is_shut():
    with pytest.raises(PermissionError):
        takeover(samples.incident("cut-off"))


def test_halted_chain_asks_for_the_consensus_log(tmp_path):
    script, a = takeover(ready("halted", "read_disk")), samples.address("validator-11")
    r, log = play(tmp_path, script, host="stopped", tip=9_310_441, address=a)
    assert r.returncode != 0 and "consensus log" in r.stderr and log == ""
    r, log = play(tmp_path, script, host="stopped", tip=9_310_441, address=a, LOG_COPIED="yes")
    assert r.returncode == 0 and '"height": "9310442"' in log


def test_hostile_values_cannot_leave_their_quotes(tmp_path):
    b = ready("halted", "read_disk")
    evil = "x'; touch " + str(tmp_path / "owned") + "; echo '\nSTATE\ntouch " + str(tmp_path / "owned") + "\n"
    d = json.loads(b["artefacts"]["old_state"]["text"])
    b["artefacts"]["old_state"]["text"] = json.dumps({**d, "signature": evil})
    play(tmp_path, takeover(b), host="stopped", tip=9_310_441, address=samples.address("validator-11"), LOG_COPIED="yes")
    assert not (tmp_path / "owned").exists()

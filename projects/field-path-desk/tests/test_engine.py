import pytest

from fieldpath.cases import BUILDS, CASES, evidence
from fieldpath.engine import BadInput, compare_builds, diagnose


def keys(out):
    return [s["key"] for s in out["plan"]]


def test_each_case_names_its_layer_and_order():
    got = {c["key"]: diagnose(c["evidence"]) for c in CASES}
    assert (got["slow-epoch"]["limit_key"], keys(got["slow-epoch"])) == ("inflight", ["inflight", "connections"])
    assert (got["rdma-collapse"]["limit_key"], keys(got["rdma-collapse"])) == ("loss", ["loss"])
    assert (got["half-the-nodes"]["limit_key"], keys(got["half-the-nodes"])) == ("numa", ["numa"])


def test_script_holds_the_changes_and_their_undo():
    s = diagnose(evidence())["script"]
    assert "echo 15360" in s and "nconnect=16 10.20.0.5:/train /mnt/train" in s and "# Undo: echo 128" in s


def test_a_slow_read_nothing_explains_blames_nobody():
    out = diagnose(evidence(nconnect=16, ahead=15360, bw="2.0GiB/s"))
    assert not out["explained"] and out["plan"] == [] and "Not explained" in out["verdict"]
    assert "not asking anyone" in out["note"]


def test_jumbo_frames_lost_on_the_path_come_first():
    out = diagnose(evidence(big="20 packets transmitted, 0 received, 100% packet loss"))
    assert out["limit_key"] == "mtu" and keys(out)[0] == "mtu"


def test_healthy_read_proposes_nothing():
    out = diagnose(evidence(nconnect=16, ahead=15360, bw="11.0GiB/s"))
    assert out["plan"] == [] and "link allows" in out["verdict"]


def test_flow_control_already_on_is_not_switched_on_again():
    out = diagnose(evidence(proto="rdma", ahead=15360, ooo=800000, pause=500, bw="2.45GiB/s"))
    assert "Flow control is on" in out["plan"][0]["title"] and "mlnx_qos" not in out["script"]


@pytest.mark.parametrize("text", [
    "",
    evidence().replace("/mnt/train", "/mnt/$(reboot)"),
    evidence().replace("10.20.0.5:/train", "10.20.0.5:/a;reboot"),
    evidence().replace("/net/ens1f0/speed", "/net/a;b/speed"),
    evidence().replace("--numjobs=8", "--numjobs=many"),
    evidence().replace("nodebind: 0", "nodebind: 0").replace("bw=1.21GiB/s", "bw=?"),
])
def test_bad_evidence_is_refused(text):
    with pytest.raises(BadInput):
        diagnose(text)


def test_a_regression_beyond_noise_holds_the_build():
    out = compare_builds(BUILDS)
    assert out["hold"] and [r["state"] for r in out["rows"]] == ["same", "same", "worse"]


def test_two_runs_decide_nothing():
    out = compare_builds("read, higher, 10 11, 12 13")
    assert out["hold"] and out["rows"][0]["state"] == "too few runs"


def test_bad_build_line_is_named():
    with pytest.raises(BadInput, match="Line 1"):
        compare_builds("read, sideways, 1, 2")


def test_a_broken_number_is_refused():
    with pytest.raises(BadInput):
        diagnose(evidence(rtt="..."))

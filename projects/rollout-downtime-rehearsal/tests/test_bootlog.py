import pytest

from rehearsal.bootlog import read_boot_log
from rehearsal.manifests import BundleError


def test_boot_and_warm_up_come_from_the_timestamps():
    found = read_boot_log(
        "2026-03-02T14:00:00.200Z INFO Starting service\n"
        "2026-03-02T14:00:37.900Z INFO Tomcat started on port 8080 (http)\n"
        "2026-03-02T14:00:38.000Z INFO GET /healthz 200\n"
        "2026-03-02T14:01:01.000Z INFO Rate cache warmed: 41200 lanes\n"
    )
    assert (found["boot_s"], found["warm_s"]) == (38, 24)
    assert "Tomcat" in found["listening_line"]


def test_a_log_without_warm_up_gives_zero():
    found = read_boot_log("2026-03-02 14:00:00,000 start\n2026-03-02 14:00:06,100 Uvicorn running on 0.0.0.0\n")
    assert (found["boot_s"], found["warm_s"]) == (7, 0)


@pytest.mark.parametrize("text", ["", "no times here", "2026-03-02T14:00:00Z only a start line"])
def test_a_log_that_never_listens_is_refused(text):
    with pytest.raises(BundleError):
        read_boot_log(text)


def test_midnight_and_offsets():
    found = read_boot_log("2026-03-02T23:59:55+00:00 boot\n2026-03-03T00:00:05+00:00 Listening on :8080\n")
    assert found["boot_s"] == 10

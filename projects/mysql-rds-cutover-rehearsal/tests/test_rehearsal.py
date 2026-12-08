"""End to end on two real servers. Skipped where MariaDB is not installed; the image build runs it with `docker run`."""

import pytest

from rehearsal.engine import rehearse
from rehearsal.faults import FAULTS
from rehearsal.servers import Servers, available

pytestmark = pytest.mark.skipif(not available(), reason="mariadb is not installed")


@pytest.fixture(scope="module")
def servers(tmp_path_factory):
    s = Servers(str(tmp_path_factory.mktemp("db")))
    s.start()
    yield s
    s.stop()


@pytest.mark.parametrize("fault", list(FAULTS))
def test_each_fault_is_found_from_server_state(servers, fault):
    result = rehearse(servers, fault)
    assert result["cause"] == fault, result["steps"]
    assert result["verdict"] == ("GO" if fault == "none" else "NO-GO")
    assert result["writes_acknowledged"] > 0
    if fault in ("replica_lag", "data_drift", "straggler_writer"):
        assert result["steps"][-1]["id"] == "abort" and result["steps"][-1]["ok"]


def test_back_to_back_runs_stay_clean(servers):
    assert [rehearse(servers, f)["verdict"] for f in ("none", "none")] == ["GO", "GO"]

import pytest
from fastapi.testclient import TestClient

from twotap import pcap
from twotap.analyze import analyze
from twotap.api import app
from twotap.sim import BY_ID, captures

WANT = {"freeze": "path_loss", "hang": "packet_size", "choppy": "queue", "slow": "server", "fine": "healthy"}


@pytest.mark.parametrize("case_id,cause", WANT.items())
def test_each_capture_pair_names_its_cause_from_the_files_alone(case_id, cause):
    dc, office = (pcap.read(pcap.write(side)) for side in captures(BY_ID[case_id]))
    assert analyze(dc, office)["cause"] == cause


@pytest.mark.parametrize("case_id", WANT)
def test_replay_with_the_change_is_healthy(case_id):
    assert analyze(*captures(BY_ID[case_id], fixed=True))["cause"] == "healthy"


def test_a_single_lost_packet_is_not_blamed_on_anyone():
    dc, office = captures(BY_ID["fine"])
    office.remove(next(p for p in office if p.size == 620))
    assert analyze(dc, office)["cause"] == "unknown"


def test_page_data_downloads_and_wrong_input():
    c = TestClient(app)
    r = c.get("/api/analyse/freeze").json()
    assert r["report"]["owner"] == "Carrier A" and str(r["measures"]["lost_down"]) in r["report"]["carrier"]
    f = c.get("/api/capture/freeze/office.pcap")
    assert len(pcap.read(f.content)) == r["packets"]["office"]
    assert c.get("/api/analyse/nope").status_code == 404
    assert c.get("/api/capture/freeze/moon.pcap").json()["detail"].startswith("side:")
    with pytest.raises(ValueError):
        pcap.read(b"nonsense")

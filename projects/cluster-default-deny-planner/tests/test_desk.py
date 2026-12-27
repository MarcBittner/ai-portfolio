"""The sample cluster worked out by hand, the repair, and the running jobs that must not hang."""
import random
import subprocess
import threading
from pathlib import Path

import kernel_check
import pytest
from fastapi.testclient import TestClient

from defaultdeny.desk import Unreadable, answer
from defaultdeny.main import MAX_BODY, create_app
from defaultdeny.sample import SAMPLE

ALL_COMPUTE = [f"cn{i:03d}" for i in range(1, 13)]


def desk(**change):
    return answer({**SAMPLE, **change})


def need(a, id):
    return next(n for n in a["needs"] if n["id"] == id)


def faults(**change):
    with pytest.raises(Unreadable) as e:
        desk(**change)
    return [(f["name"], f["line"], f["text"]) for f in e.value.faults]


def test_the_draft_stops_srun_and_open_mpi():
    a = desk()
    srun = need(a, "srun-login")
    assert (srun["state"], srun["open"], srun["total"]) == ("part", 400, 60999 - 32768 + 1)
    assert srun["stops"][0]["line"] == 8 and srun["stops"][0]["ports"] == "32768-60000, 60401-60999"
    mpi = need(a, "mpi-data")
    assert mpi["state"] == "part" and mpi["stops"][0]["ports"].startswith("1024-6817")
    # Open: 6818, 8888, 29500 and 32768-60999.
    assert mpi["open"] == 3 + 28232
    assert need(a, "dbd-login")["state"] == "closed"
    assert need(a, "login-node")["state"] == "open"
    assert sum(n["state"] != "open" for n in a["needs"]) == 5


def test_doors_nobody_asked_for():
    a = desk()
    assert [(d["role"], d["ports"]) for d in a["doors"] if d["anywhere"]] == [("compute", "8888"), ("login", "22")]
    boss = next(d for d in a["doors"] if d["role"] == "controller")
    # 65,536 addresses less the 17 hosts of the inventory.
    assert boss["strangers"] == 65536 - 17


def test_the_written_rules_let_in_the_needs_and_nothing_else():
    a = desk()
    assert a["held"] == {"needs": 21, "stopped": 0, "doors": 0, "bridge_stopped": 0}
    assert a["added"][0]["lines"] == ["SrunPortRange=61001-62000"]
    assert "8888" not in a["files"]["compute"]


def test_running_jobs_keep_their_old_ports():
    r = desk()["rollout"]
    assert [(j["id"], j["hosts"]) for j in r["hit"]] == [
        ("48211", ALL_COMPUTE[:4]), ("48217", ALL_COMPUTE[4:6]), ("48230", ["login2"]), ("48236", ALL_COMPUTE[8:11])]
    assert r["hosts"][0] == {"hosts": ["ctl1", "login1", "cn007", "cn008", "cn012"], "at": None, "job": None, "name": None}
    assert [(h["at"], h["job"]) for h in r["hosts"][1:]] == [
        ("2027-01-12T18:00:00", "48230"), ("2027-01-12T21:15:00", "48217"), ("2027-01-13T11:00:00", "48236"), ("2027-01-14T06:30:00", "48211")]


def test_the_last_job_on_a_host_decides_and_a_job_without_an_end_comes_last():
    jobs = ("JOBID|NAME|EXEC_HOST|NODELIST|END_TIME\n1|a|cn001|cn[001-002]|2027-01-01T10:00:00\n"
            "2|b|cn002|cn[002-003]|2027-01-01T12:00:00\n3|c|login1|cn004|NONE\n")
    hosts = desk(jobs=jobs)["rollout"]["hosts"]
    assert [(h["hosts"], h["at"], h["job"]) for h in hosts[1:]] == [
        (["cn001"], "2027-01-01T10:00:00", "1"), (["cn002", "cn003"], "2027-01-01T12:00:00", "2"), (["login1"], None, "3")]


def test_a_cluster_with_ranges_already_set_needs_no_bridge():
    a = desk()
    lines = {x["file"]: "\n" + "\n".join(x["lines"]) for x in a["added"]}
    b = desk(slurm=SAMPLE["slurm"] + lines["slurm.conf"], openmpi=SAMPLE["openmpi"] + lines["openmpi-mca-params.conf"], **a["files"])
    assert b["added"] == [] and b["bridge"] == [] and b["rollout"]["hit"] == [] and b["doors"] == []
    assert all(n["state"] == "open" for n in b["needs"])
    assert b["files"] == a["files"]


def test_pmix_ports_stay_open_between_nodes():
    """slurmstepd listens on a port Linux gives out, whatever SrunPortRange says. Closed, srun --mpi=pmix is killed."""
    services = "from,to,protocol,ports,why\n"
    a = desk(services=services)
    pmix = need(a, "pmix")
    assert (pmix["from"], pmix["to"], pmix["ports"], pmix["asks"]) == ("compute", "compute", "32768-60999", "slurm.conf line 8, MpiDefault")
    assert "ip saddr @compute tcp dport 32768-60999 accept" in a["files"]["compute"]
    other = desk(services=services, slurm=SAMPLE["slurm"].replace("pmix", "none"))
    assert "32768-60999" not in other["files"]["compute"] and all(n["id"] != "pmix" for n in other["needs"])


def test_a_backup_controller_reaches_the_first_one():
    two = SAMPLE["inventory"].replace("[login]", "ctl2 ansible_host=10.20.0.3\n\n[login]", 1)
    a = desk(inventory=two)
    assert need(a, "ctl-ctl")["ports"] == "6817"
    assert "ip saddr @controller tcp dport 6817 accept" in a["files"]["controller"]
    assert all(n["id"] != "ctl-ctl" for n in desk()["needs"])


def test_an_accounting_host_of_its_own():
    slurm = SAMPLE["slurm"].replace("AccountingStorageHost=ctl1", "AccountingStorageHost=db1")
    a = desk(slurm=slurm, inventory=SAMPLE["inventory"] + "\n[database]\ndb1 ansible_host=10.20.0.7\n")
    assert need(a, "dbd-back")["from"] == "db1"
    assert "ip saddr { 10.20.0.7 } tcp dport 6817 accept" in a["files"]["controller"]
    assert a["notes"] == ["No rules are checked or written for the accounting host db1."]
    assert "db1" in desk(slurm=slurm)["notes"][0] and "shut it out" in desk(slurm=slurm)["notes"][0]


def test_the_ranges_step_aside_for_ports_in_use():
    a = desk(services=SAMPLE["services"] + "any,login,tcp,61500,Portal\n")
    assert a["added"][0]["lines"] == ["SrunPortRange=62001-63000"]


def test_a_node_missing_from_the_inventory_is_named():
    a = desk(inventory=SAMPLE["inventory"].replace("cn012 ansible_host=10.20.1.22\n", ""),
             jobs="")
    assert "cn012" in a["notes"][0] and "shut them out" in a["notes"][0]


def test_loopback_counts_too():
    others = SAMPLE["compute"].replace('iif "lo" accept', "").replace("10.20.1.0/24 tcp dport 29500", "10.20.1.12-10.20.1.22 tcp dport 29500")
    a = desk(compute=others)
    [s] = next(n for n in a["needs"] if n["ports"] == "29500")["stops"]
    assert s["sources"] == "10.20.1.11"


def test_an_interface_must_be_known():
    named = SAMPLE["login"].replace("tcp dport 22 accept", 'iifname "ib0" tcp dport 22 accept')
    assert "cluster_interface" in faults(login=named)[0][2]
    a = desk(login=named, inventory=SAMPLE["inventory"] + "\n[all:vars]\ncluster_interface=eth0\n")
    assert need(a, "service-4")["state"] == "closed"


@pytest.mark.parametrize("change, where", [
    ({"slurm": " \n"}, ("slurm.conf", 1)),
    ({"slurm": "SrunPortRange=60001-6x"}, ("slurm.conf", 1)),
    ({"inventory": "[compute]\ncn1\n"}, ("inventory.ini", 2)),
    ({"openmpi": "btl_tcp_port_min_v4 = 65000\nbtl_tcp_port_range_v4 = 5000"}, ("openmpi-mca-params.conf", 2)),
    ({"services": "from,to,protocol,ports,why\nnowhere,login,tcp,22,x\n"}, ("services.csv", 2)),
    ({"services": 'from,to,protocol,ports,why\nany,login,tcp,22,"a ""quote"""\n'}, ("services.csv", 2)),
    ({"jobs": "JOBID|NAME|EXEC_HOST|NODELIST|END_TIME\n1|a|cn001|cn[001-999999]|NONE\n"}, ("squeue.txt", 2)),
    ({"jobs": "JOBID|NAME\n"}, ("squeue.txt", 1)),
    ({"login": ""}, ("login.nft", 1)),
])
def test_faults_name_the_file_and_the_line(change, where):
    assert faults(**change)[0][:2] == where


def test_all_unreadable_files_are_named_at_once():
    assert [f[0] for f in faults(slurm="nonsense", login="nonsense")] == ["slurm.conf", "login.nft"]


@pytest.mark.skipif(not kernel_check.can_run(), reason="needs root and nft")
def test_nft_itself_takes_the_written_files():
    a = desk()
    for text in [*a["files"].values(), *a["bridged"].values(), *(SAMPLE[r] for r in ("compute", "login", "controller"))]:
        r = subprocess.run(["unshare", "-n", "nft", "-c", "-f", "-"], input=text, text=True, capture_output=True)
        assert r.returncode == 0, r.stderr


@pytest.fixture
def client(tmp_path: Path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<h1>page</h1>")
    (tmp_path / "404.html").write_text("<h1>There is no page at this address</h1>")
    (tmp_path / "assets" / "a.js").write_text("1")
    return TestClient(create_app(tmp_path))


def test_the_addresses(client):
    assert client.get("/health").json() == {"status": "ok"}
    s = client.get("/api/sample")
    assert s.headers["cache-control"] == "private, no-store" and "default-src 'none'" in s.headers["content-security-policy"]
    assert client.post("/api/desk", json=s.json()["files"]).json()["held"]["stopped"] == 0
    assert client.get("/nowhere").status_code == 404
    assert "immutable" in client.get("/assets/a.js").headers["cache-control"]


def test_wrong_requests(client):
    files = client.get("/api/sample").json()["files"]
    r = client.post("/api/desk", json={**files, "slurm": "x"})
    assert r.status_code == 422 and r.json()["faults"][0]["file"] == "slurm"
    assert "Reload" in client.post("/api/desk", json={"slurm": 1}).json()["detail"]
    assert client.post("/api/desk", content=b"{").status_code == 422
    assert client.post("/api/desk", content=b"x" * (MAX_BODY + 1)).status_code == 413


def test_two_visitors_do_not_mix(client):
    files = client.get("/api/sample").json()["files"]
    got = {}

    def visit(name, jobs):
        got[name] = [client.post("/api/desk", json={**files, "jobs": jobs}).json()["rollout"]["jobs"] for _ in range(5)]

    threads = [threading.Thread(target=visit, args=x) for x in (("a", files["jobs"]), ("b", ""))]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert got == {"a": [6] * 5, "b": [0] * 5}


def test_damaged_files_never_crash(client):
    rnd = random.Random(3)
    files = client.get("/api/sample").json()["files"]
    for _ in range(300):
        key = rnd.choice(list(files))
        text = files[key]
        i, j = sorted(rnd.randrange(len(text) + 1) for _ in range(2))
        extra = rnd.choice(["{", "}", "-", "[", "]", ",", "$", "@", "\0", "é", "9" * 40, "\n"])
        cut = rnd.choice([text[:i], text[:i] + text[min(j, i + 6):], text[:i] + extra + text[i:]])
        assert client.post("/api/desk", json={**files, key: cut}).status_code in (200, 422)

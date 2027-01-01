"""What readers paste: other shapes of the same files, broken files, hostile files."""
import json
import time
from datetime import date

import pytest
from fastapi.testclient import TestClient

from bellgate import gate
from bellgate.__main__ import main as cli
from bellgate.files import fires_on, read_repo
from bellgate.main import app
from bellgate.sample import HERE, change_files, main_files

client = TestClient(app)
FILTER = "apps/filter-api/deployment.yaml"
HPA = "apps/filter-api/hpa.yaml"
PROFILE = "observability/profile.yaml"


def edited(path, old, new):
    files = change_files()
    assert old in files[path], old
    return files | {path: files[path].replace(old, new)}


def post(files, **more):
    return client.post("/api/check", json={"files": files} | more)


def test_cron_follows_the_time_zone_of_the_job():
    monday = date(2027, 1, 11)
    assert fires_on("50 8 * * 1-5", "Europe/London", monday, "Europe/London", 480, 585) == [530]
    assert fires_on("50 8 * * 2", "Europe/London", monday, "Europe/London", 480, 585) == []
    # 08:50 in Singapore is 00:50 UTC; in London's summer a UTC schedule fires an hour later on the wall clock
    assert fires_on("50 0 * * *", "UTC", monday, "Asia/Singapore", 480, 585) == [530]
    assert fires_on("50 7 * * *", "UTC", date(2027, 6, 14), "Europe/London", 480, 585) == [530]
    # both day fields set: either is enough
    assert fires_on("50 8 1 * 1", "UTC", monday, "UTC", 480, 585) == [530]


def test_pool_size_from_a_configmap_is_read():
    files = edited(FILTER, 'value: "5"', "valueFrom: { configMapKeyRef: { name: db, key: pool } }")
    files["apps/filter-api/config.yaml"] = "apiVersion: v1\nkind: ConfigMap\nmetadata: { name: db }\ndata: { pool: '3' }\n"
    repo = read_repo(files)
    assert repo.problems == [] and repo.service("filter-api").per_pod == 6


def test_terraform_variable_default_is_read():
    files = edited("infra/database.tf", '"250"', "var.limit")
    files["infra/variables.tf"] = 'variable "limit" {\n  default = 300\n}\n'
    assert read_repo(files).db.max_connections == 300


@pytest.mark.parametrize("path,old,new,says", [
    (HPA, "maxReplicas: 30", "maxReplicas: lots", "maxReplicas"),
    (HPA, "maxReplicas: 30", "maxReplicas: 99999", "99999"),
    (HPA, "averageUtilization: 60", "averageUtilization: .nan", "CPU target"),
    (HPA, "kind: HorizontalPodAutoscaler", "kind: [", "not valid YAML"),
    (FILTER, 'value: "5"', "valueFrom: { secretKeyRef: { name: a, key: b } }", "DB_POOL_SIZE"),
    (FILTER, "value: core-db", "value: other-db", "other-db"),
    (FILTER, "metadata:\n  name", "metadata: &a\n  name", None),
    (FILTER, "image: registry", "image: {{ .Values.x }} # registry", "Helm"),
    ("infra/database.tf", '"250"', "var.unknown", "var.unknown"),
    ("infra/database.tf", "resource", "resource resource {{", "not valid Terraform"),
    ("observability/last-monday.csv", "08:50,2600", "08:50,many", "many"),
    ("observability/last-monday.csv", "08:50,2600", "08:10,2600", "times must rise"),
    ("observability/last-monday.csv", "08:50,2600,300", "08:50,2600", "columns"),
    (PROFILE, "Europe/London", "Mars/Base", "Mars/Base"),
    (PROFILE, "2027-01-11", "monday", "date"),
    (PROFILE, "    cpu_ms_per_request: 4\n", "", "cpu_ms_per_request"),
])
def test_bad_files_give_a_reason_and_no_verdict(path, old, new, says):
    r = post(edited(path, old, new))
    assert r.status_code == 200
    v = r.json()["verdict"]
    if says is None:
        assert v["level"] == "hold"
    else:
        assert v["level"] == "unknown" and any(says in x for x in v["reasons"]), v


def test_alias_bomb_is_refused_quickly():
    bomb = "a: &a [x]\n" + "".join(f"b{i}: &b{i} [*{'a' if i == 0 else f'b{i - 1}'}, *a]\n" for i in range(50))
    start = time.monotonic()
    v = post(change_files() | {"x.yaml": bomb}).json()["verdict"]
    assert v["level"] == "unknown" and "aliases" in " ".join(v["reasons"])
    assert time.monotonic() - start < 2


def test_empty_and_odd_requests():
    assert post({}).json()["verdict"]["level"] == "unknown"
    assert client.post("/api/check", content=b"no").status_code == 422
    assert client.post("/api/check", content=b"[" * 100_000).status_code == 422
    assert client.post("/api/check", json={"files": {}, "traffic": 5000}).status_code == 422
    assert client.post("/api/check", content=json.dumps({"files": {"\ud800.yaml": "a: 1"}})).status_code == 422
    assert post({"a.yaml": "x" * 300_000}).status_code == 422
    assert post({f"{i}.yaml": "" for i in range(50)}).status_code == 422
    assert client.post("/api/check", content=b"x" * 1_100_000).status_code == 422


def test_live_refuses_what_it_cannot_play():
    def live(*steps, files=None):
        return client.post("/api/live", json={"files": files or change_files(), "steps": steps})
    assert live({"at": "08:52", "fix": "cap"}).status_code == 200
    assert "outside" in live({"at": "03:00", "fix": "cap"}).json()["error"]
    assert live({"at": "soon", "fix": "cap"}).status_code == 422
    assert live({"at": "08:52", "fix": "magic"}).status_code == 422
    assert live().status_code == 422
    assert "earlier version" in live({"at": "08:52", "fix": "revert"}).json()["error"]
    assert "Not needed" in live({"at": "08:52", "fix": "cap"},
                                files=edited(HPA, "maxReplicas: 30", "maxReplicas: 8")).json()["error"]


def test_large_setup_is_refused_with_the_size_that_works():
    files = edited(HPA, "maxReplicas: 30", "maxReplicas: 300")
    files["observability/last-monday.csv"] = "time,filter-api,classroom-api\n08:00,1,1\n13:59,1,1\n"
    v = post(files).json()["verdict"]
    assert v["level"] == "unknown" and "minutes" in v["reasons"][0]


def test_requests_do_not_share_anything():
    first = post(change_files(), base=main_files()).json()
    post(edited(HPA, "maxReplicas: 30", "maxReplicas: 8"))
    assert post(change_files(), base=main_files()).json() == first


def test_command_line_stops_a_pipeline(capsys, tmp_path):
    assert cli([str(HERE / "main")]) == 1
    assert "1,750 of 2,600" in capsys.readouterr().out
    assert cli([str(tmp_path)]) == 2
    assert cli([str(tmp_path / "none")]) == 2
    good = next(f for f in gate.check(change_files())["fixes"] if f["id"] == "pooler")["files"]
    for name, text in good.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    assert cli([str(tmp_path)]) == 0

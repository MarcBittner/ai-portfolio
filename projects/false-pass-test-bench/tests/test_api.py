import csv
import io
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from falsepass.main import app

c = TestClient(app)


@pytest.fixture
def ws():
    return c.get("/api/sample").json()["workspace"]


def test_health():
    assert c.get("/health").status_code == 200


def test_run_strengthen_run_report(ws):
    change = c.post("/api/strengthen", json={"workspace": ws, "requirement": "SYS-201"}).json()
    for t in ws["tests"]:
        if t["id"] == change["test"]["id"]:
            t["script"] = change["test"]["script"]
    result = c.post("/api/run", json=ws).json()
    assert next(r for r in result["requirements"] if r["id"] == "SYS-201")["verdict"] == "defect"
    r = c.post("/api/defect", json={"workspace": ws, "test": change["test"]["id"]})
    assert r.status_code == 200 and "INVALID" in r.json()["markdown"]


@pytest.mark.parametrize("change", [
    lambda w: w.update(build="9.9"),
    lambda w: w["tests"][0].update(requirement="SYS-999"),
    lambda w: w["requirements"].append(dict(w["requirements"][0])),
    lambda w: w["tests"].append(dict(w["tests"][0])),
    lambda w: w["tests"][0].update(script="x" * 9000),
    lambda w: w["requirements"][0].update(id="../x y"),
    lambda w: w.pop("tests"),
    lambda w: w.update(requirements=[{"id": f"R{i}", "text": "a"} for i in range(50)]),
])
def test_bad_workspace_is_refused_in_plain_words(ws, change):
    change(ws)
    r = c.post("/api/run", json=ws)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_oversized_and_unknown(ws):
    assert c.post("/api/run", content=b"x" * 500_000).status_code == 413
    assert c.post("/api/run", content=b"{").status_code == 422
    assert c.post("/api/strengthen", json={"workspace": ws, "requirement": "nope"}).status_code == 422
    assert c.post("/api/defect", json={"workspace": ws, "test": "TC-103"}).status_code == 409


def test_a_workspace_built_to_be_slow_is_stopped(ws):
    ws["tests"] = [{"id": f"T{i}", "requirement": "SYS-201", "title": "t",
                    "script": "for i in range(4000):\n    bench.wait(5)"} for i in range(30)]
    r = c.post("/api/run", json=ws)
    assert r.status_code == 422 and "too much" in r.json()["detail"]


def test_exports(ws):
    ws["requirements"][0]["text"] = "=1+1 " + ws["requirements"][0]["text"]
    rows = list(csv.DictReader(io.StringIO(c.post("/api/export/matrix.csv", json=ws).text)))
    assert len(rows) == 7 and rows[0]["Requirement text"].startswith("'=")
    assert next(r for r in rows if r["Requirement"] == "SYS-203")["Verdict"] == "No test"
    suite = ET.fromstring(c.post("/api/export/junit.xml", json=ws).text)
    assert suite.attrib["tests"] == "7" and suite.attrib["failures"] == "6"


def test_visitors_do_not_see_each_other(ws):
    other = json.loads(json.dumps(ws))
    other["build"] = "4.2.1"
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda w: c.post("/api/run", json=w).json(), [ws, other] * 8))
    assert all(g == got[i % 2] for i, g in enumerate(got)) and got[0] != got[1]


def test_command_line_turns_ci_red(ws, tmp_path):
    f, out = tmp_path / "w.json", tmp_path / "r.xml"
    f.write_text(json.dumps(ws))
    r = subprocess.run([sys.executable, "-m", "falsepass", str(f), "--junit", str(out)], capture_output=True, text=True,
                       env={"PYTHONPATH": "src"})
    assert r.returncode == 1 and "SYS-201" in r.stdout and out.exists()
    ws["tests"] = [t for t in ws["tests"] if t["id"] == "TC-103"]
    ws["requirements"] = [q for q in ws["requirements"] if q["id"] == "SYS-103"]
    f.write_text(json.dumps(ws))
    assert subprocess.run([sys.executable, "-m", "falsepass", str(f)], env={"PYTHONPATH": "src"},
                          capture_output=True).returncode == 0
    f.write_text("[]")
    assert subprocess.run([sys.executable, "-m", "falsepass", str(f)], env={"PYTHONPATH": "src"},
                          capture_output=True).returncode == 2


@pytest.mark.parametrize(("body", "why"), [
    ("null", "not a workspace"), ("[]", "not a workspace"), ("{", "not a workspace"), ("{}", "build is missing"),
    ('{"build": "4.2.0", "requirements": [{"id": "a b", "text": "x"}], "tests": []}', "letters"),
    ('{"build": "4.2.0", "requirements": [], "tests": []}', "at least 1"),
])
def test_a_wrong_file_is_answered_without_the_words_of_the_library(body, why):
    r = c.post("/api/run", content=body, headers={"content-type": "application/json"})
    assert r.status_code == 422 and why in r.json()["detail"] and "String" not in r.json()["detail"]


def test_csv_says_what_each_test_catches_alone(ws):
    ws["tests"].append({"id": "TC-9", "requirement": "SYS-103", "title": "",
                        "script": "bench.restart('MAINT')\nassert bench.restarts('MAINT') == 1"})
    rows = list(csv.DictReader(io.StringIO(c.post("/api/export/matrix.csv", json=ws).text)))
    got = {r["Test"]: (r["Caught by this test"], r["Caught by all its tests"]) for r in rows}
    assert got["TC-9"] == ("1 of 4", "4 of 4") and got["TC-103"] == ("4 of 4", "4 of 4")

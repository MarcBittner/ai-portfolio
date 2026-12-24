import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from weekend.main import app

c = TestClient(app)
SCRIPT = Path(__file__).parent.parent / "src/weekend/static/collect.sh"


def ask(**change):
    q = {**c.get("/api/sample").json(), **change}
    q.pop("steps")
    return c.post("/api/plan", json=q)


def test_health_and_page():
    assert c.get("/health").status_code == 200
    assert "text/html" in c.get("/").headers["content-type"]


def test_answers_are_not_cached_by_the_public_address():
    assert c.get("/api/sample").headers["cache-control"] == "private, no-store"
    assert ask().headers["cache-control"] == "private, no-store"


def test_bad_input_names_the_line():
    r = ask(evidence="hello")
    assert r.status_code == 422 and "line 1" in r.json()["detail"]
    r = ask(evidence="### host a\n### rpm -qa\nbash-5.1.8-9.el9.x86_64\n")
    assert r.status_code == 422 and "line 3" in r.json()["detail"]
    assert "Missing: due" in ask(scan="host,cve,package,fixed_version\n").json()["detail"]
    assert "not a date" in ask(today="soon").json()["detail"]
    assert "six fields" in ask(jobs="48213 train").json()["detail"]
    assert "advisory list is empty" in ask(advisories="").json()["detail"]


def test_empty_side_inputs_still_give_a_plan():
    r = ask(jobs="", scan="", repository="", inventory="")
    assert r.status_code == 200
    assert {h["name"]: h for h in r.json()["hosts"]}["db-01"]["verdict"] == "hold"


def test_real_dnf_output_shape_is_read():
    # Shape copied from dnf 4.14 on a RHEL 9 rebuild: "i" marks installed, rows repeat per kernel subpackage.
    text = ("i CVE-2099-7  Moderate/Sec.  openssl-libs-1:3.0.7-28.el9_4.x86_64\n"
            "  CVE-2099-8  Important/Sec. kernel-modules-5.14.0-427.35.1.el9_4.x86_64\n"
            "  CVE-2099-8  Important/Sec. kernel-core-5.14.0-427.35.1.el9_4.x86_64\n"
            "  RHSA-2099:1 Important/Sec. kernel-core-5.14.0-427.35.1.el9_4.x86_64\n")
    h = {x["name"]: x for x in ask(advisories=text, scan="").json()["hosts"]}
    assert [f["cve"] for f in h["db-01"]["findings"]] == ["CVE-2099-8"]


def test_collector_is_valid_shell():
    assert subprocess.run(["sh", "-n", str(SCRIPT)], check=False).returncode == 0


def test_playbook_passes_the_syntax_check_of_ansible(tmp_path):
    a = ask(decisions={"gpu-train-02": "stop"}).json()
    (tmp_path / "collect.sh").write_text(SCRIPT.read_text())
    (tmp_path / "patch.yml").write_text(a["playbook"])
    (tmp_path / "inventory.ini").write_text(c.get("/api/sample").json()["inventory"])
    r = subprocess.run([str(Path(sys.executable).parent / "ansible-playbook"), "--syntax-check", "-i", "inventory.ini", "patch.yml"],
                       cwd=tmp_path, capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stderr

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


def test_a_fleet_of_real_size_is_answered_and_a_larger_one_is_refused_in_words():
    advisories = c.get("/api/sample").json()["advisories"] + "".join(
        f"CVE-2098-{i} Important/Sec. kernel-core-5.14.0-427.{14 + i % 20}.1.el9_4.x86_64\n" for i in range(400))
    packages = "".join(f"package-{i} 0:1.{i}-1.el9.x86_64\n" for i in range(1500))
    host = ("### host h{}\n### collected\n2026-11-12T07:01:00\n### uname -r\n5.14.0-427.13.1.el9_4.x86_64\n"
            "### rpm -qa\nkernel-core 0:5.14.0-427.13.1.el9_4.x86_64\n" + packages + "### end\n")
    r = ask(evidence="".join(host.format(i) for i in range(60)), advisories=advisories, inventory="", scan="", jobs="")
    assert r.status_code == 200 and r.json()["totals"]["open_now"] == 60 * 402
    bare = host.replace(packages, "")
    r = ask(evidence="".join(bare.format(i) for i in range(300)), advisories=advisories, inventory="", scan="", jobs="")
    assert r.status_code == 422 and "Split the fleet" in r.json()["detail"]


def test_too_much_text_is_refused_with_and_without_a_stated_length():
    big = b"x" * 1_000_000
    assert c.post("/api/plan", content=big * 7).status_code == 413
    r = c.post("/api/plan", content=(big for _ in range(7)))
    assert r.status_code == 413 and "Split the fleet" in r.json()["detail"]

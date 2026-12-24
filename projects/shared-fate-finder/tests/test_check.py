"""The command line, the traffic file and the Terraform."""

import re

from sharedfate.check import check
from sharedfate.cli import main
from sharedfate.sample.source import ROOT, example, sample_files, sample_traffic
from sharedfate.scan.report import scan
from sharedfate.traffic import read_traffic

BLOCKING = """
import requests
from fastapi import FastAPI
app = FastAPI()
def ask():
    return requests.get("http://x.example", timeout=2)
@app.get("/a")
async def a():
    return ask()
"""


def test_only_a_new_finding_fails_the_build(tmp_path, capsys):
    code, known = tmp_path / "app", tmp_path / "sharedfate.json"
    code.mkdir()
    (code / "main.py").write_text(BLOCKING)
    run = ["scan", str(code), "--baseline", str(known), "--fail-on", "new"]
    assert main([*run, "--write-baseline"]) == 0
    assert main(run) == 0
    # The same finding on another line is not new.
    (code / "main.py").write_text("# moved\n\n" + BLOCKING)
    assert main(run) == 0
    # A new route that reaches the old helper is.
    (code / "main.py").write_text(BLOCKING + '@app.get("/b")\nasync def b():\n    return ask()\n')
    capsys.readouterr()
    assert main(run) == 1
    assert "NEW" in capsys.readouterr().out


def test_a_second_blocking_call_in_the_same_function_is_new(tmp_path):
    known = tmp_path / "known.json"
    (tmp_path / "main.py").write_text(BLOCKING)
    assert main(["scan", str(tmp_path), "--baseline", str(known), "--write-baseline"]) == 0
    call = '    requests.get("http://x.example", timeout=2)\n'
    (tmp_path / "main.py").write_text(BLOCKING.replace("def ask():\n", "def ask():\n" + call))
    assert main(["scan", str(tmp_path), "--baseline", str(known)]) == 1


def test_a_check_that_looks_at_nothing_does_not_pass(tmp_path):
    assert main(["scan", str(tmp_path)]) == 2
    assert main(["scan", str(tmp_path / "missing")]) == 2
    (tmp_path / "main.py").write_text(BLOCKING)
    assert main(["scan", str(tmp_path), "--baseline", str(tmp_path / "missing.json")]) == 2


def test_the_example_has_its_two_faulty_lines():
    result = scan({"main.py": example()})
    lines = example().splitlines()
    assert {(f.rule, lines[f.line - 1].split("(")[0].strip()) for f in result.findings} == {
        ("blocks-loop", "return httpx.get"), ("holds-connection", "httpx.post"), ("thread-wait", "httpx.post")}


def test_traffic_with_templates_and_with_real_paths():
    routes = scan(sample_files()).routes
    rates, ignored, assumed = read_traffic((ROOT / "traffic.csv").read_text(), routes)
    assert rates == sample_traffic() and not ignored and not assumed
    rates, ignored, _ = read_traffic("path,rpm\n/appointments/day,5\n/appointments/17?x=1,7\n/nowhere,3\n", routes)
    assert rates["GET /appointments/day"] == 5 and rates["GET /appointments/{appointment_id}"] == 7
    assert ignored == ["/nowhere,3"]


def test_terraform_routes_every_area_once_within_the_rule_limit():
    answer = check(sample_files(), (ROOT / "traffic.csv").read_text(), db_limit=50)
    text = answer["terraform"]
    assert "Never applied" in text
    for values in re.findall(r"values = \[(.*)\]", text):
        assert len(values.split(",")) <= 5
    priorities = re.findall(r"priority\s+= (\d+)", text)
    assert len(priorities) == len(set(priorities)) == 3
    assert all(f'"/{a}", "/{a}/*"' in text for a in ("claims", "notes", "payouts"))
    assert "stays in the existing service" in text and text.count("{") == text.count("}")


def test_a_package_scanned_from_inside_finds_its_own_imports():
    whole = scan(sample_files())
    inside = scan({name.removeprefix("clinic/"): text for name, text in sample_files().items()})
    assert len(inside.findings) == len(whole.findings) and not inside.unfollowed

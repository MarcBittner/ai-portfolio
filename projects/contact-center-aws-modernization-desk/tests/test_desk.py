import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ccdesk import ai, plan, standards
from ccdesk.api import RISKY, app

client = TestClient(app)
MODULES = Path(__file__).parents[1] / "terraform" / "modules"


@pytest.mark.parametrize("name", ["retail", "health"])
@pytest.mark.parametrize("volume", [1, 2, 3])
def test_generated_terraform_passes_the_standard(name, volume):
    r = client.post("/api/plan", json={"client": name, "volume": volume}).json()
    assert r["standards"]["failed"] == 0 and r["standards"]["checked"] > 30


@pytest.mark.parametrize("name", ["retail", "health"])
def test_module_calls_match_declared_variables(name):
    for b in standards.blocks(plan.build(name, 1)["main_tf"]):
        if b["kind"] != "module":
            continue
        source = (MODULES / b["type"] / "main.tf").read_text()
        declared = re.findall(r'variable "(\w+)"', source)
        passed = set(re.findall(r"(?m)^  (\w+)\s*=", b["body"])) - {"source", "providers"}
        assert passed <= set(declared)
        for var in declared:
            block = source.split(f'variable "{var}"')[1].split("variable ")[0].split("data ")[0].split("resource ")[0]
            assert var in passed or "default" in block


def test_risky_change_is_blocked_with_lines():
    r = client.post("/api/check", json={"terraform": RISKY}).json()
    problems = " ".join(f["problem"] for f in r["findings"])
    assert r["verdict"] == "block"
    for word in ("internet", "not encrypted", "public address", "Password", "public access block", "one zone"):
        assert word in problems
    assert r["findings"][0]["line"] == 1


def test_regulated_profile_needs_longer_backups():
    tf = 'module "database" {\n  backup_days = 14\n}\n'
    assert standards.check(tf, "standard")["verdict"] == "pass"
    assert standards.check(tf, "regulated")["verdict"] == "block"


def test_unreadable_text_is_not_a_pass():
    assert standards.check("hello")["verdict"] == "unreadable"
    assert standards.check('resource "aws_db_instance" "x" {')["verdict"] == "unreadable"


def test_more_calls_mean_more_nodes_and_cost():
    one, three = plan.build("retail", 1), plan.build("retail", 3)
    assert three["sizing"]["nodes"] > one["sizing"]["nodes"]
    assert three["target_monthly"] > one["target_monthly"]
    assert one["target_monthly"] < one["today_monthly"]
    assert three["sizing"]["peak_busy_pct"] <= 65


def test_note_rejects_invented_figures():
    p = plan.build("retail", 1)
    good = ai.template(p)
    assert ai.review_note(p, chat=lambda *a: (good, "model"))["source"] == "model"
    echoed = ai.review_note(p, chat=lambda *a: (ai.facts(p), "model"))
    assert "fact list" in echoed["checked"]
    bad = ai.review_note(p, chat=lambda *a: (good + " Saves $9,999.", "model"))
    assert bad["source"].startswith("Standard template") and "figures" in bad["checked"]

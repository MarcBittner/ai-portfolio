"""The text a person carries away has to be valid in its own language."""

import hcl2

from movecheck.check import analyse
from movecheck.fixes import apply
from movecheck.sample import FILES


def test_the_terraform_rule_parses_and_keeps_its_values():
    _, change = apply(FILES, "blocked:10.20.6.17:445")
    block = hcl2.loads(change.text + "\n")["resource"][0]
    (body,) = next(iter(block.values())).values()
    assert body["priority"] == 3999
    assert body["destination_port_range"].strip('"') == "445"


def test_the_kept_value_is_valid_terraform():
    _, change = apply(FILES, "destroys:azurerm_public_ip.egress")
    assert "zones" in hcl2.loads(change.text + "\n")


def test_the_real_target_network_is_the_one_in_the_plan():
    with open("sample/terraform/main.tf") as file:
        code = file.read()
    assert all(f'"{r["change"]["after"]["name"]}"' in code or f'{r["change"]["after"]["name"]} ' in code
               for r in __import__("json").loads(FILES["plan"])["resource_changes"])
    assert analyse(FILES).application == "Claims web app"

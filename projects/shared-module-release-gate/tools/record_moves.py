"""Records what real Terraform does with each case below, as the expected answers for the tests.

Usage: python tools/record_moves.py /path/to/terraform

Every case is applied once with the current module and planned with the candidate. The cases use
`terraform_data`, which is built into Terraform, so no provider and no cloud account is needed.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ONE = 'resource "terraform_data" "a" {\n  input = "x"\n}\n'
B = ONE.replace('"a"', '"b"')
C = ONE.replace('"a"', '"c"')
ZONES = 'variable "zones" {\n  type    = list(string)\n  default = ["x", "y"]\n}\n'
COUNT = ZONES + 'resource "terraform_data" "a" {\n  count = length(var.zones)\n  input = var.zones[count.index]\n}\n'
EACH = ZONES + 'resource "terraform_data" "a" {\n  for_each = toset(var.zones)\n  input    = each.key\n}\n'
CALL = 'module "m" {\n  source = "./m"\n}\n'
OUT = 'output "o" {\n  value = 1\n}\n'


def out(value):
    return OUT.replace("1", value, 1)


def mv(a, b):
    return f"moved {{\n  from = {a}\n  to   = {b}\n}}\n"


T = "terraform_data."
R = "module.m.terraform_data."
KEEP = ONE.replace("}\n", "  lifecycle {\n    prevent_destroy = true\n  }\n}\n")
TRIG = 'resource "terraform_data" "a" {\n  triggers_replace = "v1"\n}\n'
DEP = TRIG + 'resource "terraform_data" "b" {\n  triggers_replace = terraform_data.a.id\n}\n'
DEP_IN = ONE + 'resource "terraform_data" "b" {\n  input = terraform_data.a.output\n}\n'
IGNORE = TRIG.replace("}\n", "  lifecycle {\n    ignore_changes = [triggers_replace]\n  }\n}\n")
VAR = 'variable "size" {\n  type = number\n}\n'
SIZED = CALL.replace('"./m"\n', '"./m"\n  size   = 5\n')
CHECKED = (
    'variable "size" {\n  type = number\n  validation {\n    condition     = var.size >= 10\n'
    '    error_message = "Too small."\n  }\n}\n'
)
REMOVED = "removed {\n  from = terraform_data.a\n  lifecycle {\n    destroy = %s\n  }\n}\n"
CONDITION = """variable "size" {
  default = 20
}
resource "terraform_data" "c" {
  lifecycle {
    precondition {
      condition     = var.size >= %s
      error_message = "Too small."
    }
  }
}
"""
SHAPES = """variable "sets" {
  type    = map(object({ zone = string, size = optional(number, 20) }))
  default = { one = { zone = "a" }, two = { zone = "b", size = 40 } }
}
locals {
  big  = { for k, v in var.sets : k => v if v.size > 30 }
  name = join("-", ["p", lower("ROD")])
}
resource "terraform_data" "a" {
  for_each         = var.sets
  input            = format("%s/%s/%d", local.name, each.value.zone, each.value.size)
  triggers_replace = contains(keys(local.big), each.key) ? "big" : "small"
}
"""

# name: (current module, candidate module, call today, call with the candidate)
CASES = {
    "rename": (ONE, B, CALL, CALL),
    "rename_moved": (ONE, B + mv(T + "a", T + "b"), CALL, CALL),
    "count_to_each": (COUNT, EACH, CALL, CALL),
    "count_to_each_root_moves": (
        COUNT, EACH, CALL, CALL + mv(R + "a[0]", R + 'a["x"]') + mv(R + "a[1]", R + 'a["y"]')),
    "count_to_each_module_moves": (
        COUNT, EACH + mv(T + "a[0]", T + 'a["x"]') + mv(T + "a[1]", T + 'a["y"]'), CALL, CALL),
    "count_to_each_half_moved": (COUNT, EACH + mv(T + "a[0]", T + 'a["x"]'), CALL, CALL),
    "implied_add_count": (ONE, ONE.replace("input", "count = 1\n  input"), CALL, CALL),
    "implied_add_count_two": (ONE, ONE.replace("input", "count = 2\n  input"), CALL, CALL),
    "implied_drop_count": (COUNT, ONE, CALL, CALL),
    "each_is_not_implied": (ONE, ONE.replace("input", 'for_each = toset(["k"])\n  input'), CALL, CALL),
    "rename_into_count": (ONE, B.replace("input", "count = 1\n  input") + mv(T + "a", T + "b"), CALL, CALL),
    "rename_then_index": (
        ONE, B.replace("input", "count = 1\n  input") + mv(T + "a", T + "b") + mv(T + "b", T + "b[0]"), CALL, CALL),
    "rename_into_index": (ONE, B.replace("input", "count = 1\n  input") + mv(T + "a", T + "b[0]"), CALL, CALL),
    "explicit_stops_implied": (
        ONE, ONE.replace("input", "count = 2\n  input") + mv(T + "a[7]", T + "a[1]"), CALL, CALL),
    "explicit_target_stops_implied": (
        ONE + B, B.replace("input", "count = 2\n  input") + mv(T + "a", T + "b[1]"), CALL, CALL),
    "same_statement_twice": (ONE, B + mv(T + "a", T + "b"), CALL, CALL + mv(R + "a", R + "b")),
    "whole_and_instance": (
        COUNT, COUNT.replace('"a"', '"b"') + C + mv(T + "a", T + "b") + mv(T + "a[1]", T + "c"), CALL, CALL),
    "instance_and_whole": (
        COUNT, COUNT.replace('"a"', '"b"') + C + mv(T + "a[1]", T + "c") + mv(T + "a", T + "b"), CALL, CALL),
    "onto_a_moved_resource": (
        COUNT + B, COUNT.replace('"a"', '"b"') + C + mv(T + "b", T + "c") + mv(T + "a", T + "b"), CALL, CALL),
    "swap_two": (ONE + B, ONE + B + mv(T + "a", T + "b") + mv(T + "b", T + "a"), CALL, CALL),
    "chain_with_index": (
        COUNT, EACH.replace('"a"', '"c"') + mv(T + "a", T + "c") + mv(T + "c[0]", T + 'c["x"]')
        + mv(T + "c[1]", T + 'c["y"]'), CALL, CALL),
    "rename_keeps_keys": (COUNT, COUNT.replace('"a"', '"b"') + mv(T + "a", T + "b"), CALL, CALL),
    "swap_index": (COUNT, COUNT + mv(T + "a[0]", T + "a[1]"), CALL, CALL),
    "chain": (ONE, C + mv(T + "a", T + "b") + mv(T + "b", T + "c"), CALL, CALL),
    "chain_reversed_order": (ONE, C + mv(T + "b", T + "c") + mv(T + "a", T + "b"), CALL, CALL),
    "chain_from_middle": (B, C + mv(T + "a", T + "b") + mv(T + "b", T + "c"), CALL, CALL),
    "cycle": (ONE, C + mv(T + "a", T + "b") + mv(T + "b", T + "a"), CALL, CALL),
    "same_from_twice": (ONE, B + C + mv(T + "a", T + "b") + mv(T + "a", T + "c"), CALL, CALL),
    "same_to_twice": (ONE + B, C + mv(T + "a", T + "c") + mv(T + "b", T + "c"), CALL, CALL),
    "to_itself": (ONE, ONE + mv(T + "a", T + "a"), CALL, CALL),
    "from_still_declared": (ONE, ONE + B + mv(T + "a", T + "b"), CALL, CALL),
    "target_already_there": (ONE + B, B + mv(T + "a", T + "b"), CALL, CALL),
    "target_has_another_instance": (
        COUNT + B, EACH.replace('"a"', '"b"') + mv(T + "a", T + "b"), CALL, CALL),
    "trigger_dropped": (TRIG.replace('"v1"', "0"), ONE, CALL, CALL),
    "whole_and_instance_to_one_place": (
        ONE, C + mv(T + "d", T + "c") + mv(T + "d[0]", T + "c[0]"), CALL, CALL),
    "whole_and_instance_target": (
        ONE, C + mv(T + "d", T + "b") + mv(T + 'e["x"]', T + "b"), CALL, CALL),
    "root_move_before_the_bump": (COUNT, COUNT, CALL, CALL + mv(R + "a[0]", R + 'a["x"]')),
    "forced_by_attribute": (TRIG, TRIG.replace("v1", "v2"), CALL, CALL),
    "moved_and_forced": (
        TRIG, TRIG.replace("v1", "v2").replace('"a"', '"b"') + mv(T + "a", T + "b"), CALL, CALL),
    "update_in_place": (ONE, ONE.replace('"x"', '"z"'), CALL, CALL),
    "replacement_spreads": (DEP, DEP.replace("v1", "v2"), CALL, CALL),
    "update_spreads": (DEP_IN, DEP_IN.replace('"x"', '"z"'), CALL, CALL),
    "prevent_destroy_replace": (
        KEEP.replace("input", "triggers_replace"), KEEP.replace("input", "triggers_replace").replace('"x"', '"z"'),
        CALL, CALL),
    "prevent_destroy_gone_with_block": (KEEP, C, CALL, CALL),
    "prevent_destroy_index": (
        COUNT.replace("}\n", "}\n", 1).replace("[count.index]\n}", "[count.index]\n  lifecycle {\n"
                                               "    prevent_destroy = true\n  }\n}"),
        COUNT.replace('["x", "y"]', '["x"]').replace("[count.index]\n}", "[count.index]\n  lifecycle {\n"
                                                     "    prevent_destroy = true\n  }\n}"), CALL, CALL),
    "ignore_changes": (IGNORE, IGNORE.replace("v1", "v2"), CALL, CALL),
    "input_removed": (VAR + ONE, ONE, SIZED, SIZED),
    "input_required": (ONE, VAR + ONE, CALL, CALL),
    "input_rejected": (VAR + ONE, CHECKED + ONE, SIZED, SIZED),
    "input_wrong_type": (
        VAR + ONE, VAR.replace("number", "list(string)") + ONE, SIZED, SIZED),
    "output_removed": (
        ONE + OUT, ONE, CALL + 'output "x" {\n  value = module.m.o\n}\n',
        CALL + 'output "x" {\n  value = module.m.o\n}\n'),
    "removed_forget": (ONE, REMOVED % "false", CALL, CALL),
    "removed_destroy": (ONE, REMOVED % "true", CALL, CALL),
    "removed_still_declared": (ONE, ONE + REMOVED % "false", CALL, CALL),
    "output_keeps_the_old_name": (ONE + out("terraform_data.a.id"), B + mv(T + "a", T + "b")
                                  + out("terraform_data.a.id"), CALL, CALL),
    "output_reads_a_missing_input": (ONE, ONE + out("var.nope"), CALL, CALL),
    "unused_local_keeps_the_old_name": (ONE, ONE + "locals {\n  z = terraform_data.old.id\n}\n", CALL, CALL),
    "output_reads_a_missing_local": (ONE, ONE + out("local.nope"), CALL, CALL),
    "depends_on_a_missing_resource": (
        ONE, ONE.replace("input", "depends_on = [terraform_data.old]\n  input"), CALL, CALL),
    "output_with_a_loop": (ONE, ONE + out('[for x in [terraform_data.a.input] : "${x}-1"]'), CALL, CALL),
    "output_splat_over_each": (COUNT + out("terraform_data.a[*].id"), EACH + out("terraform_data.a[*].id"), CALL, CALL),
    "output_values_over_each": (COUNT, EACH + out("values(terraform_data.a)[*].id"), CALL, CALL),
    "precondition_holds": (ONE, ONE + CONDITION % "10", CALL, CALL),
    "precondition_fails": (ONE, ONE + CONDITION % "30", CALL, CALL),
    "for_each_needs_a_set": (COUNT, EACH.replace("toset(var.zones)", "var.zones"), CALL, CALL),
    "expressions": (SHAPES, SHAPES.replace("> 30", "> 10").replace('"ROD"', '"rod"'), CALL, CALL),
    "expression_default_changes": (SHAPES, SHAPES.replace("number, 20", "number, 25"), CALL, CALL),
}


def record(terraform, name, case):
    current, candidate, call, call_next = case
    env = {**os.environ, "CHECKPOINT_DISABLE": "1", "TF_IN_AUTOMATION": "1"}

    with tempfile.TemporaryDirectory() as d:
        root = Path(d)

        def run(*args):
            return subprocess.run([terraform, *args], check=False, cwd=root, env=env, capture_output=True, text=True)

        (root / "m").mkdir()
        (root / "m/main.tf").write_text(current)
        (root / "main.tf").write_text(call)
        for step in (["init", "-no-color"], ["apply", "-auto-approve", "-no-color"]):
            r = run(*step)
            assert r.returncode == 0, (name, r.stderr)
        state = json.loads((root / "terraform.tfstate").read_text())
        (root / "m/main.tf").write_text(candidate)
        (root / "main.tf").write_text(call_next)
        errors, changes = [], {}
        r = run("init", "-no-color")
        if r.returncode == 0:
            r = run("plan", "-no-color", "-out=p")
        if r.returncode:
            errors = re.findall(r"^│? ?Error: (.*)$", r.stderr, re.MULTILINE)
        else:
            plan = json.loads(run("show", "-json", "p").stdout)
            for c in plan.get("resource_changes", []):
                e = {"actions": c["change"]["actions"]}
                if "previous_address" in c:
                    e["was"] = c["previous_address"]
                changes[c["address"]] = e
    return name, {"current": current, "candidate": candidate, "call": call_next, "state": state,
                  "expected": {"errors": errors, "changes": changes}}


if __name__ == "__main__":
    tf = os.path.abspath(sys.argv[1])
    with ThreadPoolExecutor(4) as pool:
        out = dict(pool.map(lambda kv: record(tf, *kv), CASES.items()))
    version = json.loads(subprocess.run([tf, "version", "-json"], check=False, capture_output=True, text=True).stdout)
    target = Path(__file__).parent.parent / "tests/golden/moves.json"
    target.write_text(json.dumps({"terraform": version["terraform_version"], "cases": out}, indent=1) + "\n")
    for k, v in out.items():
        print(k, json.dumps(v["expected"]))

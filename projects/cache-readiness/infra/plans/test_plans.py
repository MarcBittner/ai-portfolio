#!/usr/bin/env python3
"""The committed plan files say what expected.json and README.md say they say."""
import json
import pathlib
import unittest

HERE = pathlib.Path(__file__).resolve().parent
GROUP = "module.cache.aws_elasticache_replication_group.this"
PARAMETERS = "module.cache.aws_elasticache_parameter_group.this"
IDS = {"FO1", "MEM2", "MEM3", "TF1", "TF2"}


def load(path):
    return json.loads((HERE / path).read_text())


def change(case, address=GROUP):
    for resource in load(f"{case}/plan.json")["resource_changes"]:
        if resource["address"] == address:
            return resource["change"]
    raise AssertionError(f"{case}: no {address}")


class PlanFiles(unittest.TestCase):
    def test_every_case_has_expectations(self):
        cases = sorted(p.parent.name for p in HERE.glob("*/plan.json"))
        self.assertEqual(len(cases), 5)
        for case in cases:
            expected = load(f"{case}/expected.json")
            self.assertEqual(expected["case"], case)
            for finding in expected["findings"]:
                self.assertIn(finding["id"], IDS)
                self.assertTrue(set(finding["verdict"]) <= {"pass", "warn", "fail"})
            for name in expected["inputs"].values():
                self.assertTrue((HERE / case / name).is_file())

    def test_safe_adds_a_replica_in_place(self):
        c = change("safe-add-replica")
        self.assertEqual(c["actions"], ["update"])
        self.assertEqual((c["before"]["replicas_per_node_group"], c["after"]["replicas_per_node_group"]), (1, 2))

    def test_new_key_replaces_the_group(self):
        c = change("replace-kms-key")
        self.assertEqual(c["actions"], ["delete", "create"])
        self.assertEqual(c["replace_paths"], [["kms_key_id"]])

    def test_risky_settings(self):
        c = change("risky-settings")
        self.assertFalse(c["after"]["automatic_failover_enabled"])
        self.assertFalse(c["after"]["multi_az_enabled"])
        after = {p["name"]: p["value"] for p in change("risky-settings", PARAMETERS)["after"]["parameter"]}
        self.assertEqual((after["maxmemory-policy"], after["reserved-memory-percent"]), ("allkeys-lru", "5"))

    def test_scale_out_adds_a_shard(self):
        c = change("scale-out-add-shard")
        self.assertEqual((c["before"]["num_node_groups"], c["after"]["num_node_groups"]), (3, 4))

    def test_drift_is_invisible_to_the_plan(self):
        actions = {tuple(r["change"]["actions"]) for r in load("drift/plan.json")["resource_changes"]}
        self.assertEqual(actions, {("no-op",)})
        stack, groups = [load("drift/state.json")["values"]["root_module"]], []
        while stack:
            module = stack.pop()
            stack += module.get("child_modules", [])
            groups += [r["values"] for r in module.get("resources", []) if r["type"] == "aws_elasticache_replication_group"]
        self.assertEqual([(g["num_node_groups"], g["replicas_per_node_group"]) for g in groups], [(4, 2)])


if __name__ == "__main__":
    unittest.main()

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import engine  # noqa: E402


class Planning(unittest.TestCase):
    def test_one_unit_is_held_back(self):
        plan = engine.sample()
        plan["phases"][0]["it"] = 4.5
        first = engine.analyse(plan)["phases"][0]
        ups = next(r for r in first["rows"] if r["key"] == "ups")
        self.assertEqual((ups["usable"], ups["want"]), (4.5, 4))
        plan["systems"]["ups"]["count"][0] = 3
        first = engine.analyse(plan)["phases"][0]
        self.assertEqual((first["supported"], first["limit"]), (3.0, "UPS modules"))

    def test_two_n_keeps_half(self):
        self.assertEqual(engine.surviving(9, "2N"), 4)
        self.assertEqual(engine.needed(4.5, 1.5, "2N"), 6)

    def test_long_lead_item_moves_the_date(self):
        first = engine.analyse(engine.sample())["phases"][0]
        self.assertEqual((first["ready"], first["late"], first["slowest"]), (68, 16, "Generators"))

    def test_failure_test_drops_load_when_a_system_is_short(self):
        sheet = engine.failure_test(engine.sample(), 2)
        failed = [s["system"] for s in sheet["steps"] if not s["passed"]]
        self.assertEqual(failed, ["Coolant distribution units (CDUs)"])

    def test_rack_feed_stays_under_the_continuous_rating(self):
        rack = engine.rack_circuit(132, 415, 250)
        self.assertEqual((rack["amps"], rack["per_side"], rack["load_pct"]), (193, 1, 77))
        self.assertEqual(engine.rack_circuit(132, 415, 200)["per_side"], 2)

    def test_wrong_input_names_the_field(self):
        plan = engine.sample()
        plan["systems"]["cdu"]["count"][1] = -1
        with self.assertRaisesRegex(ValueError, "CDUs.*count, phase 2"):
            engine.analyse(plan)


if __name__ == "__main__":
    unittest.main()

import itertools
import math
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import engine  # noqa: E402

ALL = engine.CHIPS * engine.WINDOWS


class Inspection(unittest.TestCase):
    def test_honest_operator_is_never_flagged(self):
        result = engine.inspect("honest", samples=ALL, units=engine.CAPACITY)
        self.assertFalse(result["caught"])
        self.assertEqual(result["truth"]["catch_chance"], 0)

    def test_full_inspection_catches_each_cheat_on_exactly_the_hidden_records(self):
        for scenario in ("shortfall", "faked", "rewritten"):
            result = engine.inspect(scenario, samples=ALL, units=engine.CAPACITY)
            flagged = [r for r in result["rows"] if r["failures"]]
            self.assertEqual(len(flagged), result["truth"]["bad_records"], scenario)
            self.assertEqual(result["truth"]["catch_chance"], 1, scenario)

    def test_edited_log_fails_its_proof(self):
        rows = engine.inspect("rewritten", samples=ALL)["rows"]
        self.assertTrue(any("not the record that was committed" in r["failures"] for r in rows))

    def test_changed_value_breaks_the_proof(self):
        result = engine.inspect("honest", samples=3)
        row = result["rows"][0]
        self.assertTrue(engine.check_proof(row["record"], row["proof"], result["root"]))
        edited = dict(row["record"], interconnect_gb=row["record"]["interconnect_gb"] + 1)
        self.assertFalse(engine.check_proof(edited, row["proof"], result["root"]))

    def test_odds_match_brute_force(self):
        detect = [1.0, 0.5, 0.25, 0, 0, 0]
        for k in (1, 3, 6):
            brute = sum(math.prod(1 - d for d in c) for c in itertools.combinations(detect, k)) / math.comb(6, k)
            self.assertAlmostEqual(engine.miss_all(detect, k), brute)

    def test_wrong_input_names_the_field(self):
        for kwargs, field in (({"samples": 0}, "samples"), ({"units": "4"}, "units"), ({"scenario": []}, "scenario")):
            with self.assertRaisesRegex(ValueError, field):
                engine.inspect(**kwargs)


if __name__ == "__main__":
    unittest.main()

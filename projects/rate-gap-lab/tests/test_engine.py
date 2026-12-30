import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import engine  # noqa: E402


def trials(rows):
    return "task,condition,event\n" + "".join(f"{t},{c},{v}\n" for t, c, v in rows)


class Checking(unittest.TestCase):
    def test_the_example_separates_real_gaps_from_noise(self):
        results = {r["outcome"]: r for r in engine.analyse(engine.sample())["results"]}
        self.assertEqual(results["leaked_key"]["verdict"], "holds")
        self.assertEqual(results["asked_a_person"]["verdict"], "not shown")

    def test_a_gap_from_one_task_is_not_called_holding(self):
        rows = [(t, c, 0) for t in range(10) for c in "ab" for _ in range(20)]
        rows = [(t, c, 1) if t == 0 and c == "b" else (t, c, v) for t, c, v in rows]
        row = engine.analyse(trials(rows))["results"][0]
        self.assertLess(row["p"], 0.05)
        self.assertEqual(row["verdict"], "weak")

    def test_published_values(self):
        self.assertAlmostEqual(engine.fisher(3, 4, 1, 4), 34 / 70)
        low, high = engine.newcombe(48, 80, 56, 70)
        self.assertAlmostEqual(low, 0.0524, places=4)
        self.assertAlmostEqual(high, 0.3339, places=4)
        self.assertEqual(engine.holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])

    def test_grader_mistakes_are_taken_out(self):
        # true rates 10% and 20%, grader catches 80% and flags 5% of clean runs
        fixed = engine.correct(125, 1000, 200, 1000, 80, 100, 5, 100)
        self.assertAlmostEqual(fixed["corrected"][0], 0.10)
        self.assertAlmostEqual(fixed["corrected"][1], 0.20)
        self.assertLess(fixed["interval"][0], 0.10)
        self.assertGreater(fixed["interval"][1], 0.10)

    def test_planned_size_reaches_its_power(self):
        planned = engine.plan(5, 15, 80)
        self.assertGreater(planned["simulated_power"], 0.74)
        self.assertLess(engine.plan(5, 25, 80)["per_condition"], planned["per_condition"])

    def test_wrong_input_names_the_field_and_line(self):
        with self.assertRaisesRegex(ValueError, "trials: line 3"):
            engine.analyse("task,condition,event\n1,a,0\n1,b,yes\n")
        with self.assertRaisesRegex(ValueError, "exactly 2"):
            engine.analyse("task,condition,event\n1,a,0\n")
        with self.assertRaisesRegex(ValueError, "other"):
            engine.plan(5, 5)
        with self.assertRaisesRegex(ValueError, "caught"):
            engine.correct(1, 10, 2, 10, None, 10, 0, 10)


if __name__ == "__main__":
    unittest.main()

import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from threshold_report import pick, report


def c(visit, score):
    return {"visitId": visit, "score": score}


class ThresholdReport(unittest.TestCase):
    def test_two_close_candidates_are_left_to_a_person(self):
        self.assertIsNone(pick([c("RO-1", 0.80), c("RO-2", 0.75)], 0.7))

    def test_clear_leader_is_linked(self):
        self.assertEqual(pick([c("RO-2", 0.45), c("RO-1", 0.90)], 0.7), "RO-1")

    def test_higher_threshold_links_fewer_and_wrong_links_show(self):
        reviews = [{"externalId": "a", "candidates": [c("RO-1", 0.9)]},
                   {"externalId": "b", "candidates": [c("RO-9", 0.6)]}]
        rows = report(reviews, {"a": "RO-1", "b": ""}, (0.5, 0.8))
        self.assertEqual([(r["linked"], r["right"]) for r in rows], [(2, 1), (1, 1)])


if __name__ == "__main__":
    unittest.main()

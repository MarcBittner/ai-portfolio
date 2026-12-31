import unittest

import lambda_handler
from hydro import rainfall, stage

LEVELS = {"action": 10.0, "minor": 12.0, "moderate": 14.0, "major": 16.0}


class StageTests(unittest.TestCase):
    def test_category_at_each_threshold(self):
        for feet, name in ((9.9, "normal"), (10, "action"), (12, "minor"), (14, "moderate"), (16, "major")):
            self.assertEqual(stage.flood_category(feet, LEVELS), name)

    def test_rise_and_worst(self):
        self.assertEqual(stage.rise_per_hour([1.0]), 0.0)
        self.assertEqual(stage.rise_per_hour([1.0, 2.0, 4.0]), 1.5)
        self.assertEqual(stage.worst(["action", "major", "normal"]), "major")


class RainfallTests(unittest.TestCase):
    def test_return_period(self):
        self.assertEqual(rainfall.six_hour_total([9, 1, 1, 1, 1, 1, 1]), 6)
        self.assertEqual(rainfall.return_period(1.0), 0)
        self.assertEqual(rainfall.return_period(5.0), 50)


class HandlerTests(unittest.TestCase):
    def test_all_gauges(self):
        out = lambda_handler.handler({})
        self.assertEqual(out["status"], 200)
        self.assertEqual(len(out["gauges"]), 4)
        self.assertEqual(out["worst"], "moderate")

    def test_one_and_unknown(self):
        self.assertEqual(len(lambda_handler.handler({"gauge": "DEMO2"})["gauges"]), 1)
        self.assertEqual(lambda_handler.handler({"gauge": "NOPE"})["status"], 404)

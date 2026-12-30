import unittest

from blueprint.engine import blueprint, plan

FIXED = {"banners": {"owner": True, "metric": True}, "local": {"metric": True}}


def waves(p):
    return {w["id"]: w["wave"] for w in p["workflows"]}


class PlanTest(unittest.TestCase):
    def test_first_wave_is_repeatable_ready_low_risk_work(self):
        self.assertEqual(plan()["waves"][0]["ids"], ["social", "banners"])
        self.assertEqual(waves(plan())["film"], 3)
        self.assertIn("Not first: Hero TV film", plan()["pushback"])

    def test_blocker_and_unready_inputs_keep_work_out_of_wave_one(self):
        self.assertEqual(waves(plan({"social": {"stance": "blocker"}}))["social"], 2)
        self.assertEqual(waves(plan({"banners": {"data_ready": False}}))["banners"], 2)

    def test_nothing_ready_gives_no_date(self):
        p = plan({k: {"data_ready": False} for k in ("social", "banners", "concepts")})
        self.assertTrue(p["time_to_value"].startswith("No date"))

    def test_blueprint_is_refused_while_a_pilot_is_stuck(self):
        with self.assertRaisesRegex(ValueError, "Not sent.*Retail banner resizing.*Market localisation"):
            blueprint({}, "film", "A. Reader")
        text = blueprint(FIXED, "film", "A. Reader")
        self.assertIn("Signed off by: A. Reader", text)
        self.assertIn("## Wave 1", text)

    def test_blueprint_needs_a_named_person(self):
        with self.assertRaisesRegex(ValueError, "approver"):
            blueprint(FIXED, "film", "   ")

    def test_wrong_input_names_the_field(self):
        for bad in ({"nope": {}}, {"social": {"hours": 1}}, {"social": {"stance": "maybe"}}, {"social": {"owner": "yes"}}):
            with self.assertRaises(ValueError):
                plan(bad)


if __name__ == "__main__":
    unittest.main()

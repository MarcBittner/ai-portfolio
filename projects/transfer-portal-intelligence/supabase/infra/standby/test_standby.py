import unittest

import standby as s


class Cloud:
    def __init__(self, on=False, routed=True):
        self.on, self.routed, self.calls = on, routed, []

    def on_standby(self): return self.on
    def primary_routed(self): return self.routed
    def fail_over(self): self.on = True; self.calls.append("over")
    def fail_back(self): self.on = False; self.calls.append("back")


class Pages:
    def __init__(self, **up): self.up = up
    def ok(self, host): return self.up[{s.HOST: "public", s.PRIMARY_HOST: "primary", s.STANDBY_HOST: "standby"}[host]]


def run(cloud, pages, n):
    w = s.Watcher(cloud, pages, log=lambda m: None)
    for _ in range(n):
        w.step()
    return w


class Switch(unittest.TestCase):
    def test_healthy_primary_is_left_alone(self):
        c = Cloud(); run(c, Pages(public=True, primary=True, standby=True), 100)
        self.assertEqual(c.calls, [])

    def test_switches_on_the_third_failure_not_before(self):
        c = Cloud(); w = run(c, Pages(public=False, primary=False, standby=True), 2)
        self.assertEqual(c.calls, [])
        w.step(); self.assertEqual(c.calls, ["over"])

    def test_one_good_check_resets_the_count(self):
        c, p = Cloud(), Pages(public=False, primary=False, standby=True)
        w = run(c, p, 2); p.up["public"] = True; w.step(); p.up["public"] = False; w.step(); w.step()
        self.assertEqual(c.calls, [])

    def test_never_switches_to_a_dead_standby(self):
        c = Cloud(); run(c, Pages(public=False, primary=False, standby=False), 20)
        self.assertEqual(c.calls, [])

    def test_goes_back_after_three_good_checks(self):
        c = Cloud(on=True); w = run(c, Pages(public=True, primary=True, standby=True), 2)
        self.assertEqual(c.calls, [])
        w.step(); self.assertEqual(c.calls, ["back"])

    def test_stays_on_standby_while_the_public_route_is_broken(self):
        c = Cloud(on=True, routed=False); w = run(c, Pages(public=True, primary=True, standby=True), 20)
        self.assertEqual(c.calls, [])
        c.routed = True; w.step(); self.assertEqual(c.calls, ["back"])

    def test_notices_a_switch_made_by_hand(self):
        c = Cloud(); w = run(c, Pages(public=True, primary=False, standby=True), 1)
        c.on = True
        for _ in range(45): w.step()
        self.assertTrue(w.standby); self.assertEqual(c.calls, [])


if __name__ == "__main__":
    unittest.main()

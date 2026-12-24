"""The figures the guided path shows, worked out by hand from the day counts in rules.py.

Likely days: interfaces 5+5+15+5 = 30, guardrails 2+5+2+8 = 17, three steps to label 3*8 = 24, shared 45. Total 116.
With buffer: 15*1.2 + 15*1.7 + 17*1.25 + 24*1.5 + 45*1.3 = 159.25, so 160 days at $900.
Discovery: 24*1.5 + 18*1.3 = 59.4, so 60 days. Prices divide by 1 - 0.35.
"""
from sowcheck import rules, samples


def test_the_guided_path_by_hand():
    d = samples.SAMPLES["utility"]
    est = rules.estimate(d)
    assert (est["likely_days"], est["buffered_days"]) == (116, 160)
    assert est["cost_buffered"] == 144_000 and d.fee == 120_000
    assert est["discovery_price"] == round(60 * 900 / 0.65) == 83_077
    assert est["build_cap"] == round(100 * 900 / 0.65) == 138_462
    assert rules.cases_needed(0.99, 0.995) == 1182
    steps = [s.model_copy(update={"spike_accuracy": 99.5 / 100, "labelled": 2000}) if s.id == "match" else s
             for s in d.steps]
    # one step less to label: 59.4 - 12 = 47.4, so 48 days
    assert rules.estimate(d.model_copy(update={"steps": steps}))["discovery_price"] == round(48 * 900 / 0.65) == 66_462

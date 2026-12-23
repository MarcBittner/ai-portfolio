from golive import data, rules, x12


def run(strip_zeros=False, drop_prefix=False, complete=False):
    return x12.match(x12.parse_835(data.remit_835()), x12.parse_pm_export(data.pm_export(complete)),
                     strip_zeros, drop_prefix)


def test_parser_reads_claims_and_denial_codes():
    claims = x12.parse_835(data.remit_835())
    assert len(claims) == 50
    assert claims[0]["reasons"][0]["code"] == "CO-197"


def test_match_rate_rises_with_each_mapping_rule():
    rates = [run()["rate"], run(True)["rate"], run(True, True)["rate"], run(True, True, True)["rate"]]
    assert rates == sorted(rates) and rates[2] == 96.0 and rates[3] == 100.0


def test_stage_follows_the_first_open_criterion():
    account = next(a for a in data.accounts() if a["key"] == "northgate")
    account["match"] = 96.0
    assert rules.assess(account, 98)["stage"] == "Claim mapping"
    assert rules.assess(account, 95)["stage"] == "Go-live readiness"


def test_paying_on_outcomes_changes_who_leads():
    rows = [rules.assess(a, 98) for a in data.accounts()]
    lead = {p: rules.scorecard(rows, data.ADS, p)[0]["ads"] for p in ("go_lives", "outcomes")}
    assert lead["go_lives"] != lead["outcomes"]


def test_new_rollouts_call_for_hires():
    rows = [rules.assess(a, 98) for a in data.accounts()]
    assert rules.capacity(rows, data.ADS, 0)["hires"] == 0
    assert rules.capacity(rows, data.ADS, 12)["hires"] > 0

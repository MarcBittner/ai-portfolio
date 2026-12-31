from casedesk import data, rules


def test_peak_case_by_hand():
    c = rules.case("mesa", "ev", adoption_pct=10, price=0.5, value_per_kw=100)
    assert c["outcome"] == 6.6  # 290,000 x 0.19 x 0.10 x 1.2 kW
    assert c["value"] == 661_200
    assert c["net3"] == 3 * (661_200 - 145_000) - 90_000


def test_breakeven_is_where_net_turns_positive():
    c = rules.case("mesa", "ev")
    below = rules.case("mesa", "ev", adoption_pct=c["breakeven_pct"] - 0.2)
    above = rules.case("mesa", "ev", adoption_pct=c["breakeven_pct"] + 0.2)
    assert below["net3"] < 0 < above["net3"]


def test_computed_draft_passes_the_check_for_every_offer():
    for key, account in data.ACCOUNTS.items():
        for module in set(data.MODULES) - set(account["owned"]):
            for pct in (None, 0.5, 100):
                c = rules.case(key, module, adoption_pct=pct)
                result = rules.check(c, rules.draft(c))
                assert result["ok"], (key, module, pct, result["issues"])


def test_invented_numbers_and_promises_are_caught():
    c = rules.case("mesa", "ev")
    found = [i["found"].lower() for i in rules.check(c, rules.sample_ai_text(c))["issues"]]
    assert "guarantee" in found and "will save" in found and "30" in found and "40%" in found


def test_a_slightly_wrong_figure_is_caught():
    c = rules.case("mesa", "ev")
    wrong = rules.draft(c).replace(f"{c['meters']:,} meters", f"{c['meters'] + 1000:,} meters")
    assert not rules.check(c, wrong)["ok"]


def test_rfp_never_invents_an_answer():
    r = rules.rfp({}, [q for q, _ in data.QUESTIONS])
    empty = [row["id"] for row in r["rows"] if not row["answer"]]
    assert empty == ["Q6", "Q7"] and not r["ready"]
    done = rules.rfp({"Q6": "a", "Q7": "b"}, [q for q, _ in data.QUESTIONS])
    assert done["ready"]

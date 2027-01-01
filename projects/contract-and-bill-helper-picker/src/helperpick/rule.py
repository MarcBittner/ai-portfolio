"""The rule for what to build first, written before any answer was recorded."""

NEEDED = 14
SENTENCE = (f"Build the cheapest way that gets at least {NEEDED} of 16 right for the people who ask and has no wrong answer that states a sum of money. "
            "Cheapest means the lowest computed price of a month with 1,000 questions.")


def good_enough(way):
    return way["right"] >= NEEDED and way["wrong_money"] == 0


def build_first(ways):
    fit = [w for w in ways if good_enough(w)]
    return min(fit, key=lambda w: (w["month_price"], w["way"]))["way"] if fit else None

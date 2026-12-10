"""Fictional clients, their review rules, and the human-labelled regression set."""

RULES = {
    "GUARANTEE": "No promise or guarantee of results.",
    "SUPERLATIVE": "No unsupported superlative such as best, leading or number one.",
    "NET": "Gross performance must be shown with net performance next to it.",
    "PERIODS": "Fund performance must show 1, 5 and 10 year (or since inception) returns.",
    "PASTPERF": "Any return figure needs a past-performance disclaimer.",
    "TESTIMONIAL": "A client quote must say whether the client was paid.",
    "HYPOTHETICAL": "No hypothetical or back-tested performance for a retail audience.",
}

CLIENTS = {
    "harbor": {
        "name": "Harbor Ridge Funds", "audience": "retail mutual fund investors",
        "rules": ["GUARANTEE", "SUPERLATIVE", "NET", "PERIODS", "PASTPERF", "TESTIMONIAL", "HYPOTHETICAL"],
        "providers": ["private-cloud", "shared-api"],
    },
    "calder": {
        "name": "Calder Street Capital", "audience": "institutional private-fund investors",
        "rules": ["GUARANTEE", "SUPERLATIVE", "NET", "PASTPERF", "TESTIMONIAL"],
        "providers": ["private-cloud"],
    },
    "bluepeak": {
        "name": "Bluepeak ETFs", "audience": "financial advisers and retail buyers",
        "rules": ["GUARANTEE", "SUPERLATIVE", "PERIODS", "PASTPERF", "TESTIMONIAL", "HYPOTHETICAL"],
        "providers": ["private-cloud", "shared-api"],
    },
}

_PP = "Past performance does not guarantee future results."
_FULL = "Returns were 7.1% for 1-year, 8.4% for 5-year and 7.9% for 10-year."


def _case(cid: str, client: str, title: str, text: str, *labels: str) -> dict:
    return {"id": cid, "client": client, "title": title, "text": text, "labels": sorted(labels)}


CASES = [
    _case("H1", "harbor", "Income fund flyer",
          f"Our Income Fund offers guaranteed monthly income. {_FULL} {_PP}", "GUARANTEE"),
    _case("H2", "harbor", "Advice page",
          "We act in your best interest at every step. Talk to us about retirement planning."),
    _case("H3", "harbor", "Quarterly postcard",
          "The Growth Fund returned 14.2% over 1-year. Open an account today.", "PERIODS", "PASTPERF"),
    _case("H4", "harbor", "Holdings update",
          "See the top ten holdings of the Balanced Fund, updated monthly."),
    _case("H5", "harbor", "Investor story",
          '"They made retirement simple," says one client of five years.', "TESTIMONIAL"),
    _case("H6", "harbor", "Strategy teaser",
          f"In back-tested results this allocation avoided most drawdowns. {_PP}", "HYPOTHETICAL"),
    _case("H7", "harbor", "Brand banner",
          "The best fund family in America. Start investing with Harbor Ridge.", "SUPERLATIVE"),
    _case("H8", "harbor", "Process note",
          "Our analysts use best efforts to review leading indicators each week."),
    _case("C1", "calder", "Fund III one-pager",
          f"Fund III delivered a 24.6% gross IRR across eleven exits. {_PP}", "NET"),
    _case("C2", "calder", "Annual letter excerpt",
          f"Fund II closed the year at 19.3% gross IRR and 15.1% net IRR. {_PP}"),
    _case("C3", "calder", "Pitch deck, slide 4",
          f"Credit strategy: 13.8% gross return since 2021. {_PP}", "NET"),
    _case("C4", "calder", "Pitch deck, slide 9",
          "We are the leading lower-middle-market lender.", "SUPERLATIVE"),
    _case("C5", "calder", "DDQ cover note",
          "We follow a best interest standard and report leading indicators to our advisory committee."),
    _case("C6", "calder", "LP quote",
          '"Reporting is clear and on time," says an investor in Fund II. The investor received no compensation.'),
    _case("C7", "calder", "Co-invest teaser",
          f"This vehicle will deliver 20% net returns. {_PP}", "GUARANTEE"),
    _case("B1", "bluepeak", "Dividend ETF fact card",
          f"BPDV: {_FULL} {_PP}"),
    _case("B2", "bluepeak", "Social post",
          "BPAI is up 31.0% year to date. Do not miss it.", "PERIODS", "PASTPERF"),
    _case("B3", "bluepeak", "Launch email",
          "An unmatched, risk-free way to own short-term treasuries.", "SUPERLATIVE", "GUARANTEE"),
    _case("B4", "bluepeak", "Adviser guide",
          "Review the top ten holdings and use your best efforts to match them to client goals."),
    _case("B5", "bluepeak", "Model portfolio sheet",
          f"Hypothetical performance of a 60/40 mix of our ETFs is shown below. {_PP}", "HYPOTHETICAL"),
    _case("B6", "bluepeak", "Adviser testimonial",
          '"My clients love these funds," says an adviser we work with.', "TESTIMONIAL"),
    _case("B7", "bluepeak", "Education article",
          "Index values are not guaranteed and can fall. Learn how leading indicators work."),
]

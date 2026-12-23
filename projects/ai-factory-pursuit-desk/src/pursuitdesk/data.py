"""Invented territory: every organisation, site and person here is made up."""

ELEMENTS = {
    "metrics": ("Metrics", "Value Engineer", "Agree the number the buyer will judge this by"),
    "economic_buyer": ("Economic buyer", "Account Executive", "Meet the person who can sign the capital spend"),
    "decision_criteria": ("Decision criteria", "Customer Engineer", "Get the written technical and commercial criteria"),
    "decision_process": ("Decision process", "Account Executive", "Map the approval steps and their dates"),
    "paper_process": ("Paper process", "Account Executive", "Walk legal, procurement and utility paperwork"),
    "pain": ("Identified pain", "Account Executive", "Confirm what it costs them to wait"),
    "champion": ("Champion", "Account Executive", "Find someone who sells this when we are not there"),
    "competition": ("Competition", "Customer Engineer", "Name the alternative: campus build, cloud rental or doing nothing"),
}


def _m(confirmed: str = "", partial: str = "") -> dict:
    state = {k: {"status": "missing", "note": ""} for k in ELEMENTS}
    for status, text in (("confirmed", confirmed), ("partial", partial)):
        for item in filter(None, text.split("|")):
            key, note = item.split(":", 1)
            state[key] = {"status": status, "note": note}
    return state


def accounts() -> list[dict]:
    return [
        {"id": "cierzo", "name": "Cierzo Wind Holdings", "segment": "Renewable energy operator", "call": "Commit",
         "close": "Q2", "modules": 3, "discount": 6,
         "site": {"name": "Mesa Alta substation", "mw": 48, "usd_mwh": 24, "ready_months": 2,
                  "power": "Curtailed wind, interconnect already energised"},
         "meddpicc": _m(
             "pain:About a quarter of output is curtailed and earns nothing|metrics:Revenue per curtailed MWh|"
             "champion:VP of development is building the board case|economic_buyer:Chief financial officer met twice|"
             "decision_criteria:Written list received|competition:Battery storage is the alternative",
             "decision_process:Board meets monthly, date not set")},
        {"id": "harbor", "name": "Harbor Row Colocation", "segment": "Colocation provider", "call": "Commit",
         "close": "Q1", "modules": 2, "discount": 14,
         "site": {"name": "Pier 9 campus", "mw": 22, "usd_mwh": 71, "ready_months": 5,
                  "power": "Utility upgrade approved, not yet built"},
         "meddpicc": _m(
             "pain:Turning away high-density tenants|champion:Head of sales engineering",
             "metrics:Wants a yield figure, none agreed|economic_buyer:Chief executive named, not met")},
        {"id": "nimbus", "name": "Nimbus Lattice Cloud", "segment": "NeoCloud platform", "call": "Best case",
         "close": "Q2", "modules": 6, "discount": 8,
         "site": {"name": "Prairie North", "mw": 60, "usd_mwh": 46, "ready_months": 4,
                  "power": "Power purchase agreement signed"},
         "meddpicc": _m(
             "pain:Signed tenant demand with no capacity|metrics:Months to first billed GPU hour|"
             "economic_buyer:Founder and chief executive|champion:VP of infrastructure|"
             "decision_criteria:Delivery date first, price second",
             "paper_process:Lender consent needed|competition:A campus developer is bidding")},
        {"id": "redmesa", "name": "Redmesa Data Centers", "segment": "AI data center operator", "call": "Commit",
         "close": "Q1", "modules": 4, "discount": 4,
         "site": {"name": "Ocotillo yard", "mw": 40, "usd_mwh": 52, "ready_months": 1,
                  "power": "Energised, shell capacity unused"},
         "meddpicc": _m(
             "pain:Anchor tenant start date at risk|metrics:Payback inside four years|"
             "economic_buyer:President signs, met in person|decision_criteria:Scored sheet shared|"
             "decision_process:Investment committee on the second Tuesday|paper_process:Redlines returned once|"
             "champion:Head of capacity planning|competition:Cloud rental, ruled out on margin")},
        {"id": "basin", "name": "Basin Gas Recovery Partners", "segment": "Stranded energy owner", "call": "Best case",
         "close": "Q3", "modules": 2, "discount": 0,
         "site": {"name": "Wellfield 4", "mw": 26, "usd_mwh": 31, "ready_months": 14,
                  "power": "Turbines not yet permitted"},
         "meddpicc": _m("pain:Flared gas with penalties rising", "champion:Operations director, new in role")},
        {"id": "research", "name": "State Research Computing Authority", "segment": "Public sector", "call": "Pipeline",
         "close": "Q4", "modules": 1, "discount": 3,
         "site": {"name": "North data hall lot", "mw": 14, "usd_mwh": 63, "ready_months": 9,
                  "power": "Funded substation work under way"},
         "meddpicc": _m("pain:Researchers wait weeks for GPU time|decision_process:Competitive tender, dates published",
                        "champion:Deputy director|metrics:Queue wait time")},
    ]

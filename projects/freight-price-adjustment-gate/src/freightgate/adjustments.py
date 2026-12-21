from .guardrails import Adjustment

CATALOG = [
    Adjustment("ai-lift-chi-dal", "ai", "Raise Chicago to Dallas by 5%", "Chicago IL > Dallas TX", False, 0.05,
               "Booked quotes on this lane sit well under market; the model sees room to move toward it."),
    Adjustment("ai-lift-min-kc", "ai", "Raise Minneapolis to Kansas City by 9%", "Minneapolis MN > Kansas City MO",
               False, 0.09, "The model sees thin margin on this lane and proposes a large lift. It sits inside every guardrail."),
    Adjustment("human-lift-la-phx", "human", "Raise Los Angeles to Phoenix by 6%", "Los Angeles CA > Phoenix AZ",
               False, 0.06, "A dispatcher notes carriers on this lane keep accepting without pushback."),
    Adjustment("ai-lift-all", "ai", "Raise every lane by 15%", None, False, 0.15,
               "Average win rate is high, so the model proposes a broad increase."),
    Adjustment("ai-peak-cut", "ai", "Cut peak-season quotes by 8%", None, True, -0.08,
               "Peak quotes lose more often than off-peak; the model proposes buying volume."),
    Adjustment("human-cut-sea-boi", "human", "Cut Seattle to Boise by 4%", "Seattle WA > Boise ID", False, -0.04,
               "A broker asked for a sharper rate on a lane that feels slow."),
    Adjustment("human-cut-all", "human", "Cut every lane by 10%", None, False, -0.10,
               "Sales leadership wants more wins this quarter."),
]
BY_ID = {a.id: a for a in CATALOG}

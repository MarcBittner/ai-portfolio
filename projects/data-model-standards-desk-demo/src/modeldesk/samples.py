"""Made-up data and six sample models, each with the version a reviewer would send back."""

import random
from datetime import date, timedelta

MARKETS = [("Alder Bay", "North"), ("Birch Falls", "North"), ("Cedar Plains", "South"),
           ("Dune Harbor", "South"), ("Elm Ridge", "West"), ("Fern Valley", "West")]
CHANNELS = ["digital", "radio", "tv"]


def rows():
    rng = random.Random(7)
    days = [(date(2026, 9, 1) + timedelta(d)).isoformat() for d in range(56)]
    spend = []
    for day in days:
        for market, _ in MARKETS:
            for channel in CHANNELS:
                spend.append((len(spend) + 1, day, market, channel, rng.randrange(2_000, 90_000)))
    answers = []
    for i in range(1, 901):
        answers.append((f"R{i:04d}", rng.choice(days), rng.choice(MARKETS)[0],
                        rng.choice(["support", "support", "oppose", "unsure"])))
    answers += rng.sample(answers, 12)  # redelivered lines
    return spend, answers


def spec(description, key, columns, extra=""):
    lines = [f"description: {description}", f"key: {key}", f"unique: {key}", f"not_null: {key}"]
    if extra:
        lines.append(extra)
    lines += [f"column.{name}: {text}" for name, text in columns]
    return "\n".join(lines)


STG_SPEND_SQL = """SELECT row_id AS spend_id, day, market, channel, cost_cents
FROM raw_ad_spend"""

STG_SPEND_SPEC = spec(
    "One row per spend line as delivered", "spend_id",
    [("spend_id", "Line number from the source"), ("day", "Day of the spend"),
     ("market", "Market name"), ("channel", "tv, radio or digital"), ("cost_cents", "Spend in cents")],
    "accepted.channel: digital, radio, tv\nref.market: dim_market.market")

STG_ANSWERS_SQL = """SELECT response_id, day, market, answer
FROM (
  SELECT response_id, day, market, answer,
         ROW_NUMBER() OVER (PARTITION BY response_id ORDER BY day) AS copy
  FROM raw_responses
)
WHERE copy = 1"""

STG_ANSWERS_SPEC = spec(
    "One row per survey response", "response_id",
    [("response_id", "Response number"), ("day", "Day answered"), ("market", "Market name"),
     ("answer", "support, oppose or unsure")],
    "accepted.answer: oppose, support, unsure\nref.market: dim_market.market")

DIM_SQL = """SELECT market, region
FROM raw_markets"""

DIM_SPEC = spec("One row per market", "market",
                [("market", "Market name"), ("region", "Sales region")])

FCT_FAST_SQL = """SELECT day, market, day_cents,
       SUM(day_cents) OVER (PARTITION BY market ORDER BY day) AS to_date_cents
FROM (
  SELECT day, market, SUM(cost_cents) AS day_cents
  FROM stg_ad_spend
  GROUP BY day, market
)"""

FCT_SLOW_SQL = """SELECT s.day, s.market, SUM(s.cost_cents) AS day_cents,
       (SELECT SUM(p.cost_cents) FROM stg_ad_spend p
        WHERE p.market = s.market AND p.day <= s.day) AS to_date_cents
FROM stg_ad_spend s
GROUP BY s.day, s.market"""

FCT_SPEC = spec(
    "Spend per market and day, with the running total", "day, market",
    [("day", "Day of the spend"), ("market", "Market name"), ("day_cents", "Spend that day in cents"),
     ("to_date_cents", "Spend from the first day in cents")],
    "ref.market: dim_market.market")

SUPPORT_GOOD_SQL = """SELECT a.market, d.region, COUNT(*) AS responses,
       SUM(a.answer = 'support') AS supporters
FROM stg_survey_responses a
JOIN dim_market d ON d.market = a.market
GROUP BY a.market, d.region"""

SUPPORT_BAD_SQL = """SELECT a.market, d.region, COUNT(*) AS responses,
       SUM(a.answer = 'support') AS supporters
FROM raw_responses a
JOIN dim_market d ON d.market = a.market
GROUP BY a.market, d.region"""

SUPPORT_COLS = [("market", "Market name"), ("region", "Sales region"),
                ("responses", "Responses counted once each"), ("supporters", "Responses that said support")]
SUPPORT_SPEC = spec("Survey support per market", "market", SUPPORT_COLS, "ref.market: dim_market.market")

WEEKLY_GOOD_SQL = """SELECT strftime('%Y-%W', day) AS week, market, SUM(day_cents) AS spend_cents
FROM fct_spend_daily
GROUP BY week, market"""

WEEKLY_BAD_SQL = """SELECT * FROM (
  SELECT strftime('%Y-%W', day) AS week, market, SUM(day_cents) / 100.0 AS spend
  FROM fct_spend_daily
  WHERE day >= '2026-09-07'
  GROUP BY week, market
)"""

WEEKLY_SPEC = spec(
    "Spend per market and week", "week, market",
    [("week", "Year and week number"), ("market", "Market name"), ("spend_cents", "Spend that week in cents")],
    "ref.market: dim_market.market")

MODELS = [
    {"name": "stg_ad_spend", "about": "Clean staging model.",
     "sql": STG_SPEND_SQL, "spec": STG_SPEND_SPEC},
    {"name": "stg_survey_responses", "about": "The source sometimes delivers a response twice.",
     "sql": "SELECT response_id, day, market, answer\nFROM raw_responses", "spec": STG_ANSWERS_SPEC,
     "fix_sql": STG_ANSWERS_SQL},
    {"name": "dim_market", "about": "A dimension nobody finished documenting.",
     "sql": DIM_SQL, "spec": "description: One row per market\nkey: market\ncolumn.market: Market name",
     "fix_spec": DIM_SPEC},
    {"name": "fct_spend_daily", "about": "Correct answers, but the running total rereads the table for every row.",
     "sql": FCT_SLOW_SQL, "spec": FCT_SPEC, "fix_sql": FCT_FAST_SQL},
    {"name": "fct_support_by_market", "about": "Skips the staging layer, so repeats are counted.",
     "sql": SUPPORT_BAD_SQL, "spec": spec("Survey support per market", "market", SUPPORT_COLS),
     "fix_sql": SUPPORT_GOOD_SQL, "fix_spec": SUPPORT_SPEC},
    {"name": "rpt_spend_weekly", "about": "A report written in a hurry.",
     "sql": WEEKLY_BAD_SQL, "spec": "key: week, market\ncolumn.week: Week",
     "fix_sql": WEEKLY_GOOD_SQL, "fix_spec": WEEKLY_SPEC},
]
UPSTREAM = [("dim_market", DIM_SQL), ("stg_ad_spend", STG_SPEND_SQL),
            ("stg_survey_responses", STG_ANSWERS_SQL), ("fct_spend_daily", FCT_FAST_SQL)]

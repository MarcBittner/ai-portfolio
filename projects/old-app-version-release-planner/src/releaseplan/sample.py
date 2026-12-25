"""An invented meal-planning subscription: website, iPhone and Android app, one Python API with an assistant."""
import datetime as dt

from .models import Plan

ASSISTANT, PLAN, DELIVERY, ORDER = "POST /assistant/reply", "GET /subscription", "GET /delivery", "GET /orders/{id}"

BLOCKS = ["text", "list"]


def reads(blocks: dict, price: str, delivery: dict, street: str) -> dict:
    return {
        ASSISTANT: {"blocks[].type": blocks, "blocks[].text": "string?"},
        PLAN: {"plan": "string", "price": price, "renews_on": "string"},
        DELIVERY: delivery,
        ORDER: {"id": "string", "status": "string", "address.street": street},
    }


CRASHES = {"one_of": BLOCKS, "unknown": "crash"}
SKIPS = {"one_of": [*BLOCKS, "recipe_card"], "unknown": "skip"}
WINDOW = {"window.from": "string", "window.to": "string"}
OLD_SLOT = {"slot": "string"}

V64 = reads(SKIPS, "any", WINDOW, "string?")
V62 = reads(CRASHES, "number", WINDOW, "string?")
V60 = reads(CRASHES, "number", WINDOW, "string")
V58 = reads(CRASHES, "number", OLD_SLOT, "string")


def build(name: str, runtime: str, stuck: int, users: list[int], contract: dict) -> dict:
    platform, version = name.rsplit(" ", 1)
    return {"name": name, "platform": platform, "version": version, "runtime": runtime, "stuck": stuck,
            "users": users, "reads": contract}


BUILDS = [
    build("iPhone 6.4", "rn-6.4", 0, [0, 41_000, 88_000, 109_000, 118_400], V64),
    build("iPhone 6.2", "rn-6.2", 0, [121_000, 80_300, 34_100, 17_600, 12_900], V62),
    build("iPhone 5.8", "", 1_500, [2_600, 2_350, 2_150, 2_000, 1_900], V58),
    build("Android 6.4", "rn-6.4", 0, [0, 18_000, 49_000, 71_000, 82_100], V64),
    build("Android 6.2", "rn-6.2", 0, [79_000, 63_000, 39_000, 24_000, 16_300], V62),
    build("Android 6.0", "rn-6.0", 300, [17_500, 14_300, 11_000, 8_100, 6_200], V60),
    build("Android 5.8", "", 1_700, [3_000, 2_750, 2_500, 2_300, 2_200], V58),
]

CHANGES = [
    {
        "id": "recipe-card", "title": "Assistant answers with recipe cards", "endpoint": ASSISTANT,
        "before": {"blocks": [{"type": "text", "text": "Try a lentil soup."}]},
        "after": {"blocks": [{"type": "text", "text": "Try this one."},
                             {"type": "recipe_card", "recipe_id": "r-118", "minutes": 25}]},
        "value_per_week": 9_000, "loss_per_user_week": 0.4, "loses": "the assistant screen",
        "work": {"web": 1.5}, "keep_old": {"backend": 4}, "carry_days": 0.5, "patch_days": 1.5,
    },
    {
        "id": "currency", "title": "Prices in the customer's currency", "endpoint": PLAN,
        "before": {"plan": "Family", "price": 59.9, "renews_on": "2026-02-01"},
        "after": {"plan": "Family", "price": {"amount": 59.9, "currency": "CAD"}, "renews_on": "2026-02-01"},
        "value_per_week": 14_000, "loss_per_user_week": 2.5, "loses": "the subscription screen",
        "work": {"web": 1, "backend": 1}, "keep_old": {"backend": 2}, "carry_days": 0.25, "patch_days": 2,
    },
    {
        "id": "pickup", "title": "Pickup orders without an address", "endpoint": ORDER,
        "before": {"id": "o-88", "status": "packed", "address": {"street": "Elm Street 4"}},
        "after": {"id": "o-91", "status": "packed", "address": None},
        "value_per_week": 3_000, "loss_per_user_week": 0.3, "loses": "the order screen",
        "work": {"web": 1, "backend": 1}, "keep_old": {"backend": 2}, "carry_days": 0.25, "patch_days": 1,
    },
    {
        "id": "slot", "title": "Remove the old delivery slot field", "endpoint": DELIVERY,
        "before": {"slot": "Tue 9-12", "window": {"from": "09:00", "to": "12:00"}},
        "after": {"window": {"from": "09:00", "to": "12:00"}},
        "value_per_week": 1_500, "loss_per_user_week": 0.1, "loses": "the delivery time",
        "work": {"backend": 0.5}, "keep_old": {"backend": 0.5}, "carry_days": 0.5, "patch_days": 1,
    },
    {
        "id": "allergy", "title": "Allergy warnings on assistant answers", "endpoint": ASSISTANT,
        "before": {"blocks": [{"type": "text", "text": "Try a peanut curry."}]},
        "after": {"blocks": [{"type": "text", "text": "Try a peanut curry."}], "warnings": ["peanut"]},
        "value_per_week": 8_000, "loss_per_user_week": 0.4, "loses": "the assistant screen",
        "work": {"backend": 1, "web": 0.5}, "keep_old": {"backend": 1}, "carry_days": 0.25, "patch_days": 1,
    },
]


def sample(today: dt.date | None = None) -> Plan:
    today = today or dt.date.today()
    return Plan.model_validate({
        "week_of": today - dt.timedelta(days=today.weekday()), "weeks": 8, "limit_pct": 3, "patch_reach_pct": 92,
        "day_cost": 800, "app_value_per_user_week": 6, "quit_pct": 20,
        "free_days": {"backend": 5, "mobile": 4, "web": 4}, "builds": BUILDS, "changes": CHANGES,
    })

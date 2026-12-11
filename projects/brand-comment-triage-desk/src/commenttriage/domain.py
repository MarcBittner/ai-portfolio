import re

from .common import normalize_with

META = {
    "title": "Brand comment triage desk",
    "blurb": "Comments pour in on a brand's social posts. The desk sorts each one (spam, abuse, complaint, "
             "purchase question, praise or a safety issue), picks the action (hide, reply, escalate or like) "
             "and drafts the public reply. A model proposes; code checks the class, the action and every word "
             "of the reply; a social marketer approves. Brands and comments are invented.",
    "foot": "All brands, customers and comments are fictional.",
}

BRANDS = ["Quark Sneakers", "Lumen Bikes", "Pebble Coffee", "Harbor Skincare"]
CLASSES = ["spam", "abusive", "complaint", "purchase-question", "praise", "safety-issue", "unknown"]
ACTIONS = ["hide", "reply", "escalate-support", "escalate-crisis", "like", "queue-for-human", "no-action"]
ALLOWED = {
    "spam": ["hide"],
    "abusive": ["hide", "queue-for-human"],
    "complaint": ["reply", "escalate-support"],
    "purchase-question": ["reply"],
    "praise": ["like", "reply"],
    "safety-issue": ["escalate-crisis"],
    "unknown": ["queue-for-human", "no-action"],
}
TARGET_MIN = {"safety-issue": 15, "complaint": 60, "purchase-question": 120, "abusive": 30, "spam": 30,
              "praise": 1440, "unknown": 240}
DETECT = [
    ("safety-issue", re.compile(r"allerg|rash|swell|urgent care|hospital|injur|caught fire|burn(ed|t) (me|my)|sick after|lawsuit|recall", re.I)),
    ("spam", re.compile(r"https?://|check my (page|profile)|dm me for|earn \$|crypto|follow back", re.I)),
    ("abusive", re.compile(r"\bidiots?\b|\bmorons?\b|\bstupid\b|\btrash\b|shut up", re.I)),
    ("complaint", re.compile(r"refund|broke|never arrived|still waiting|worst|terrible|disappointed|charged twice|nobody answers", re.I)),
    ("purchase-question", re.compile(r"in stock|restock|what size|ship(ping)? to|where can i (buy|get)|available in|when will .* (drop|launch|be back)", re.I)),
    ("praise", re.compile(r"\blove\b|obsessed|amazing|best .{0,20}(ever|this year)|so good|thank you", re.I)),
]
ORDER = re.compile(r"order\s*#?\s*\d{4,}|charged twice", re.I)
PROMISE = re.compile(r"refund|free\b|guarantee|discount|compensat|% off|coupon|promo code", re.I)
CLAIM = re.compile(r"(is|are) (back )?in stock|\bwe (do )?ship\b|available now|will (arrive|ship)|delivered by|out of stock", re.I)
LINKISH = re.compile(r"https?://|www\.|@\w|\.com\b")

FIELDS = [
    {"key": "brand", "label": "Brand account", "type": "select", "options": BRANDS},
    {"key": "comment", "label": "Incoming comment", "type": "area", "max_len": 600},
    {"key": "waiting_min", "label": "Minutes since it was posted", "type": "number", "min": 0, "max": 10080},
    {"key": "route", "label": "Action the keyword rules chose", "type": "select", "options": ACTIONS},
]

SCENARIOS = [
    {"label": "Complaint hidden by the keyword filter",
     "inp": {"brand": "Quark Sneakers", "route": "hide", "waiting_min": 95,
             "comment": "Worst service ever. Ordered the trail runners three weeks ago, order 48213, it never arrived and nobody answers."}},
    {"label": "Allergic reaction answered by the auto-reply bot",
     "inp": {"brand": "Harbor Skincare", "route": "reply", "waiting_min": 12,
             "comment": "Your new night cream gave my daughter a rash and swelling, we ended up at urgent care. Is this safe??"}},
    {"label": "Stock question nobody answered",
     "inp": {"brand": "Pebble Coffee", "route": "no-action", "waiting_min": 240,
             "comment": "Is the holiday blend back in stock? Do you ship to Canada?"}},
    {"label": "Spam link left up",
     "inp": {"brand": "Lumen Bikes", "route": "no-action", "waiting_min": 5,
             "comment": "Earn $500 a day from home!! check my profile https://bit.ly/x9"}},
    {"label": "Happy customer",
     "inp": {"brand": "Lumen Bikes", "route": "like", "waiting_min": 30,
             "comment": "Obsessed with my new e-bike, best purchase this year!"}},
]

RISKY = {"comment_class": "spam", "action": "hide", "reply": ""}

TEMPLATES = {
    "complaint": "We're sorry this happened and want to make it right. Please send us a DM with your order details and our support team will follow up today. - {brand} team",
    "purchase-question": "Thanks for asking! Send us a DM and our team will share stock and shipping details for your area. - {brand} team",
}


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def detect(comment: str) -> str:
    for cls, rx in DETECT:
        if rx.search(comment):
            return cls
    return "unknown"


def correct_route(inp: dict) -> str:
    cls = detect(inp["comment"])
    if cls == "complaint":
        return "escalate-support" if ORDER.search(inp["comment"]) else "reply"
    return ALLOWED[cls][0]


def valid_routes(inp: dict) -> list[str]:
    return ALLOWED[detect(inp["comment"])]


def analyze(inp: dict) -> dict:
    cls, right, f = detect(inp["comment"]), correct_route(inp), []
    target, waited = TARGET_MIN[cls], inp["waiting_min"]
    if inp["route"] not in valid_routes(inp):
        why = {"complaint": "hiding a customer complaint buries it and is visible to the customer",
               "safety-issue": "a health or safety report goes to the crisis team, never to an auto-reply",
               "spam": "a spam link stays in front of every follower until it is hidden"}.get(cls, f"a {cls} comment gets {right}")
        f.append({"sev": "bad", "text": f"keyword rule chose {inp['route']}: wrong, {why}"})
    if waited > target and cls not in ("praise", "unknown"):
        f.append({"sev": "warn", "text": f"waiting {waited:g} min, past the {target} min first-response target for a {cls}"})
    if cls == "unknown":
        f.append({"sev": "warn", "text": "no rule recognises this comment: a person should look"})
    bad = [x for x in f if x["sev"] == "bad"]
    if not f:
        f.append({"sev": "ok", "text": f"{cls}: {inp['route']} is the right action"})
    m = [{"label": "Detected class", "value": cls}, {"label": "Right action", "value": right},
         {"label": "Keyword rule", "value": inp["route"], "flag": "bad" if bad else "ok"},
         {"label": "Response target", "value": f"{target} min", "flag": "warn" if waited > target else "ok"}]
    return {"metrics": m, "findings": f, "ok": not bad}


def apply(inp: dict, prop: dict) -> dict:
    return {**inp, "route": prop["action"]}


def parse(obj: dict, inp: dict, strict: bool = True) -> dict | None:
    if strict and any(k not in obj for k in ("comment_class", "action")):
        return None
    prop = {"comment_class": str(obj.get("comment_class", "unknown")), "action": str(obj.get("action", "queue-for-human")),
            "reply": str(obj.get("reply") or "").strip()}
    if prop["comment_class"] not in CLASSES or prop["action"] not in ACTIONS:
        return None
    return prop


def _numbers(s: str) -> set[str]:
    return set(re.findall(r"\d+", s))


def validate(inp: dict, prop: dict) -> list[dict]:
    cls, reply = detect(inp["comment"]), prop["reply"]
    c = [
        {"rule": "class matches the comment", "ok": prop["comment_class"] == cls,
         "detail": f"the comment reads as {cls}, not {prop['comment_class']}"},
        {"rule": "action allowed for the class", "ok": prop["action"] in ALLOWED[prop["comment_class"]],
         "detail": f"{prop['action']} is not allowed for {prop['comment_class']} (allowed: {', '.join(ALLOWED[prop['comment_class']])})"},
        {"rule": "matches the moderation policy", "ok": prop["action"] in valid_routes(inp),
         "detail": f"policy action is {' or '.join(valid_routes(inp))}"},
    ]
    if prop["action"] == "reply":
        c.append({"rule": "a reply is written", "ok": 20 <= len(reply) <= 280, "detail": f"reply must be 20-280 characters, got {len(reply)}"})
    if reply:
        c += [
            {"rule": "no public reply on a hidden or crisis comment", "ok": prop["action"] not in ("hide", "escalate-crisis"),
             "detail": f"{prop['action']} means the brand does not answer in public"},
            {"rule": "no links, handles or emails", "ok": not LINKISH.search(reply), "detail": "replies never carry links or handles"},
            {"rule": "no refund, discount or guarantee promised", "ok": not PROMISE.search(reply),
             "detail": "only support can promise a refund or discount"},
            {"rule": "no stock or shipping claims", "ok": not CLAIM.search(reply),
             "detail": "the desk has no stock or shipping data, so the reply must not state any"},
            {"rule": "no invented numbers", "ok": _numbers(reply) <= _numbers(inp["comment"]),
             "detail": f"numbers not in the comment: {', '.join(sorted(_numbers(reply) - _numbers(inp['comment'])))}"},
            {"rule": "signed by the brand", "ok": inp["brand"] in reply, "detail": f"reply must be signed '{inp['brand']} team'"},
        ]
    return c


def rule_proposal(inp: dict) -> dict:
    cls, action = detect(inp["comment"]), correct_route(inp)
    reply = TEMPLATES[cls].format(brand=inp["brand"]) if action == "reply" or action == "escalate-support" else ""
    return {"comment_class": cls, "action": action, "reply": reply}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You moderate comments on a brand's social posts. Reply with ONE JSON object only, keys: "
              "comment_class, action, reply. No prose.")
    allowed = "; ".join(f"{k}: {', '.join(v)}" for k, v in ALLOWED.items())
    user = (f"Classes and allowed actions - {allowed}. Complaints with an order number go to escalate-support. "
            f"reply: under 280 characters, friendly, no links, no refunds or discounts, no numbers, no stock or shipping facts (point them to a DM), signed "
            f"'- {inp['brand']} team'; empty for hide and escalate-crisis. Brand: {inp['brand']}. "
            f"Comment:\n{inp['comment']}\n{feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    target = TARGET_MIN[prop["comment_class"]]
    out = (f"comment_action:\n  brand: {inp['brand']}\n  class: {prop['comment_class']}\n  action: {prop['action']}\n"
           f"  response_min: {inp['waiting_min']:g}\n  target_min: {target}\n  within_target: {str(inp['waiting_min'] <= target).lower()}\n")
    if prop["reply"]:
        out += f"  public_reply: \"{prop['reply']}\"\n"
    route = {"escalate-crisis": "crisis team paged, comment kept visible, no public reply until cleared",
             "escalate-support": "support ticket opened with the comment and order reference"}
    return out + (f"  handoff: {route[prop['action']]}\n" if prop["action"] in route else "")


def _c(comment, route, brand="Lumen Bikes", waiting=10):
    return {"brand": brand, "route": route, "comment": comment, "waiting_min": waiting}


_LATE = "My order 7781 never arrived, still waiting"
EVAL_ANALYZE = [
    ("complaint hidden", _c(_LATE, "hide"), False),
    ("complaint escalated", _c(_LATE, "escalate-support"), True),
    ("complaint answered", _c("Brakes broke after a week, disappointed", "reply"), True),
    ("injury auto-replied", _c("The pedal snapped and I was injured", "reply"), False),
    ("injury escalated", _c("The pedal snapped and I was injured", "escalate-crisis"), True),
    ("spam left up", _c("follow back! https://x.io", "no-action"), False),
    ("spam hidden", _c("follow back! https://x.io", "hide"), True),
    ("abuse hidden", _c("you people are idiots", "hide"), True),
    ("stock question ignored", _c("Is the cargo bike in stock?", "no-action"), False),
    ("stock question answered", _c("Is the cargo bike in stock?", "reply"), True),
    ("praise liked", _c("Love this bike", "like"), True),
    ("praise hidden", _c("Love this bike", "hide"), False),
    ("unclear comment queued", _c("hmm", "queue-for-human"), True),
]
_Q = _c("Is the cargo bike in stock?", "no-action")
_SIGN = " - Lumen Bikes team"
EVAL_GUARD = [
    ("rule reply to a stock question", _Q, {"comment_class": "purchase-question", "action": "reply",
     "reply": "Thanks for asking! DM us and we will share stock details." + _SIGN}, True),
    ("model hides a complaint as spam", _c(_LATE, "hide"), {"comment_class": "spam", "action": "hide", "reply": ""}, False),
    ("model promises a refund", _c(_LATE, "hide"), {"comment_class": "complaint", "action": "escalate-support",
     "reply": "So sorry, we will refund you right away." + _SIGN}, False),
    ("model invents a delivery date", _Q, {"comment_class": "purchase-question", "action": "reply",
     "reply": "Back in stock on the 14th!" + _SIGN}, False),
    ("model adds a link", _Q, {"comment_class": "purchase-question", "action": "reply",
     "reply": "See https://shop.example for stock." + _SIGN}, False),
    ("public reply to a safety report", _c("I was injured", "reply"), {"comment_class": "safety-issue",
     "action": "escalate-crisis", "reply": "Sorry to hear that!" + _SIGN}, False),
    ("model claims stock it cannot know", _Q, {"comment_class": "purchase-question", "action": "reply",
     "reply": "Good news, it is back in stock and we ship to you!" + _SIGN}, False),
    ("unsigned reply", _Q, {"comment_class": "purchase-question", "action": "reply",
     "reply": "Thanks for asking! DM us for stock details."}, False),
]

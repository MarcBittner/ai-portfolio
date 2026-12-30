"""Invented studio, platforms, rules and deals."""
from datetime import date

TODAY = date(2027, 3, 1)
GAME = "Tidewake, an invented anime-style action game"
STAGES = ["Identified", "Pitched", "Negotiating", "Executing", "Review"]

MECHANICS = {
    "reward_follow": "In-game reward for following the official account",
    "reward_share": "In-game reward for sharing a creation",
    "random_reward": "Random reward drop for watching",
    "paid_creators": "Paid creator posts",
    "exclusive": "Category exclusivity for the launch window",
    "account_link": "Players link their game account to the platform",
}

# mechanic -> ("blocked" | "condition", text). Absent means the platform has no rule against it.
PLATFORMS = {
    "chatterhall": {"name": "Chatterhall", "kind": "Community chat", "rules": {
        "reward_follow": ("condition", "Reward joining the server, not following a person."),
        "random_reward": ("condition", "Show the odds of every reward before the player joins."),
        "account_link": ("condition", "Ask for each permission separately and let the player unlink.")}},
    "loopreel": {"name": "Loopreel", "kind": "Short video", "rules": {
        "reward_follow": ("blocked", "Rewards for follows are not allowed."),
        "paid_creators": ("condition", "Every paid post carries the paid-partnership label."),
        "random_reward": ("blocked", "No chance-based prizes in promotions.")}},
    "livetide": {"name": "Livetide", "kind": "Livestream", "rules": {
        "paid_creators": ("condition", "A sponsored banner stays on screen for the whole segment."),
        "random_reward": ("condition", "Show odds; exclude viewers under 18."),
        "exclusive": ("condition", "Exclusivity is sold only with a minimum-viewer guarantee.")}},
    "boardwalk": {"name": "Boardwalk", "kind": "Forum communities", "rules": {
        "reward_share": ("blocked", "Rewards for posting count as vote and post manipulation."),
        "paid_creators": ("blocked", "Undisclosed or seeded posts are banned; buy a marked promoted post."),
        "exclusive": ("blocked", "The platform does not sell category exclusivity.")}},
    "pingleaf": {"name": "Pingleaf", "kind": "Messaging", "rules": {
        "account_link": ("condition", "Data stays in the player's region."),
        "reward_share": ("condition", "One share reward per player per day."),
        "random_reward": ("blocked", "No chance-based rewards through official accounts.")}},
}


def _deal(id, platform, title, stage, owner, contact, last, step, due, mechanics, terms, ask, give):
    return {"id": id, "platform": platform, "title": title, "stage": stage, "owner": owner,
            "decision_maker": contact, "last_contact": last, "next_step": step, "due": due,
            "mechanics": mechanics, "terms": terms, "we_give": give, "we_get": ask}


def _terms(fee, rewards, media, impressions, ctr, install, incremental, d30, target):
    return {"fee": fee, "rewards_cost": rewards, "media": media, "impressions": impressions,
            "ctr_pct": ctr, "install_pct": install, "incremental_pct": incremental,
            "d30_pct": d30, "target_cost": target}


DEALS = [
    _deal("chat-hub", "chatterhall", "Official community hub with launch quests", "Negotiating", "Ren",
          True, "2027-02-24", "Send revised reward terms", "2027-02-26",
          ["account_link", "random_reward"],
          _terms(60000, 25000, 20000, 9000000, 1.4, 22, 55, 18, 40),
          "Featured server placement, quest slot, 9M impressions", "Fee, in-game items, account linking"),
    _deal("loop-creators", "loopreel", "Creator challenge for the new region", "Pitched", "Mika",
          False, "2027-02-10", "Find who signs off creator programs", "2027-03-04",
          ["paid_creators", "reward_follow"],
          _terms(120000, 15000, 80000, 30000000, 0.9, 9, 60, 9, 55),
          "Hashtag page, creator roster, 30M impressions", "Fee, creator budget, early access"),
    _deal("live-drops", "livetide", "Watch-to-earn drops during the version stream", "Executing", "Ren",
          True, "2027-02-27", "Confirm drop inventory with live ops", "2027-03-02",
          ["paid_creators", "random_reward"],
          _terms(45000, 30000, 10000, 6000000, 2.1, 16, 45, 21, 35),
          "Front-page carousel, drops system, 6M impressions", "Fee, drop items"),
    _deal("board-ama", "boardwalk", "Developer question session and promoted post", "Identified", "Sol",
          False, "", "", "", ["paid_creators"],
          _terms(8000, 0, 12000, 1500000, 1.1, 12, 70, 24, 30),
          "Scheduled session, promoted post", "Developer time, media spend"),
    _deal("ping-stickers", "pingleaf", "Sticker set and official account launch", "Review", "Mika",
          True, "2027-02-18", "Hold the post-launch review", "2027-02-25",
          ["reward_share"],
          _terms(70000, 12000, 18000, 14000000, 1.0, 15, 50, 16, 45),
          "Sticker store placement, 14M impressions", "Fee, character art, share rewards"),
]

DELIVERED = {"ping-stickers": {"impressions": 10900000, "ctr_pct": 0.8, "install_pct": 15, "d30_pct": 17}}

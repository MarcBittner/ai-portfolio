"""This morning's page: which of the candidate trends pass, and what stands on each card."""

import datetime as dt
import functools
import json
import math
import random

from . import model, past, pipeline, rules

LEVELS = {1: "People are posting", 2: "Posting and searching",
          3: "Posting, searching and first sales"}
NUMBERS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
           "Eleven", "Twelve", "Thirteen", "Fourteen"]
TEST_SIZES = [(1_500_000, 64), (4_500_000, 100), (None, 196)]
REPEATS_MAKE_IT_LOUD, LOUD_POSTS = 3, 100
SHOWN = 3


def day(d: dt.date, weekday=False, year=False) -> str:
    text = f"{d.day} {d:%B}"
    if year:
        text += f" {d.year}"
    return f"{d:%A} {text}" if weekday else text


def money(cents: int) -> str:
    return f"-${-cents / 100:,.2f}" if cents < 0 else f"${cents / 100:,.2f}"


def shelf_day(kind: str, settings: dict) -> dt.date:
    """Design, tools, production, the laboratory's test of what was made, sea, into shops."""
    w = settings["weeks_to_shelf"]
    morning = dt.date.fromisoformat(settings["morning"])
    start = morning + dt.timedelta(weeks=w["design"] + w["tools"][kind])
    shut = dt.date.fromisoformat(settings["factory_closed"]["from"])
    opens = dt.date.fromisoformat(settings["factory_closed"]["to"]) + dt.timedelta(days=1)
    if shut <= start < opens:
        start = opens
    end = start + dt.timedelta(weeks=w["production"])
    if start < shut < end:
        end += opens - shut
    return end + dt.timedelta(weeks=w["lab_test"] + w["sea"] + w["into_shops"])


def holiday_days(kind: str, settings: dict) -> int:
    never = dict(settings, factory_closed={"from": "2100-01-01", "to": "2100-01-02"})
    return (shelf_day(kind, settings) - shelf_day(kind, never)).days


def costing(c: dict) -> dict:
    """Every part in whole cents, so that the parts add up."""
    factory, tools, lab = (int(c[k]) for k in ("factory_cents", "tools_cents", "laboratory_cents"))
    pieces, price = int(c["first_run_pieces"]), int(c["shop_price_cents"])
    parts = {"factory": factory, "share of the tools": round(tools / pieces),
             "laboratory test": round(lab / pieces), "sea freight": int(c["freight_cents"]),
             "import duty": round(factory * float(c["duty_rate"]))}
    landed = sum(parts.values())
    gets = round(price * float(c["maker_share"]))
    before_upfront = gets - factory - parts["sea freight"] - parts["import duty"]
    return {"parts": parts, "landed": landed, "price": price, "maker_gets": gets,
            "stays": gets - landed, "upfront": tools + lab, "first_run": pieces,
            "payback_pieces": math.ceil((tools + lab) / before_upfront)
            if before_upfront > 0 else None}


def test_size(upfront_cents: int) -> int:
    return next(n for limit, n in TEST_SIZES if limit is None or upfront_cents < limit)


@functools.cache
def false_winners(n: int, runs: int = 2000) -> int:
    """How often the stopping rule calls a winner although both toys are liked the same."""
    rng = random.Random(n)
    lead, wrong = 2 * math.sqrt(n), 0
    for _ in range(runs):
        ahead = 0
        for _ in range(n):
            ahead += 1 if rng.random() < 0.5 else -1
            if ahead >= lead:
                wrong += 1
                break
    return wrong


class Desk:
    def __init__(self, data=past.DATA, posts=None):
        self.settings = json.loads((data / "settings.json").read_text(encoding="utf-8"))
        self.morning = dt.date.fromisoformat(self.settings["morning"])
        self.limits = rules.Limits(**json.loads((data / "limits.json").read_text()))
        self.trends = pipeline.read_trends(data)
        posts = pipeline.read_posts(data) if posts is None else posts
        self.posts = rules.as_known(posts, self.morning)
        self.texts = {p["post"]: p["text"] for p in self.posts}
        self.placed = pipeline.placements(self.trends, self.posts, data)
        self.samples = pipeline.samples(self.trends, self.posts, self.placed)
        self.recorded = pipeline.recorded("cards", data)
        self.past = past.load(data)
        self.past_views = past.measured(self.past)
        self.hand = past.read_csv("hand_sorted.csv", data)
        self.costs = {c["trend"]: c for c in past.read_csv("costs.csv", data)}
        site = {r["week"]: r for r in pipeline.read_csv("site_totals.csv", data)}
        searches = rules.as_known(pipeline.read_csv("searches.csv", data), self.morning)
        sales = rules.as_known(pipeline.read_csv("sales.csv", data), self.morning)
        ranks = rules.as_known(pipeline.read_csv("shop_ranks.csv", data), self.morning)
        weeks = sorted(w for w in site if w + dt.timedelta(weeks=52) in site)
        year = [w + dt.timedelta(weeks=52) for w in weeks]
        year = [w for w in year if site[w]["arrived"] <= self.morning]
        by_trend = {t["id"]: [] for t in self.trends}
        for p in self.posts:
            if p["post"] in self.placed and self.placed[p["post"]] in by_trend:
                by_trend[self.placed[p["post"]]].append(p)
        self.facts = {}
        for t in self.trends:
            tid = t["id"]
            weekly = pipeline.weekly_posts(by_trend[tid], site, year)
            search = pipeline.weekly_search(
                [r for r in searches if r["request"] == f"request {tid}"], t["search_term"])
            units, left_out = pipeline.weekly_sales([r for r in sales if r["item"] == t["item"]])
            m = rules.measure(self.morning, weekly, search, units)
            shelf = shelf_day(t["kind"], self.settings)
            lead = math.ceil((shelf - self.morning).days / 7)
            self.facts[tid] = {
                "trend": t, "m": m, "weekly": weekly, "units": units, "left_out": left_out,
                "shelf": shelf, "lead": lead, "holiday": holiday_days(t["kind"], self.settings),
                "alike": past.similar(weekly, self.past, lead, self.settings["similar"]),
                "rank": [int(r["rank_in_toys_online_shop"]) for r in ranks
                         if r["item"] == t["item"]],
                "money": costing(self.costs[tid]),
                "crowd": self._crowd(by_trend[tid], weekly),
            }
            self.facts[tid]["loud"] = self._loud_reason(self.facts[tid])

    def _crowd(self, posts, weekly):
        since = weekly[-pipeline.RECENT]["week"]
        recent = [p for p in posts if p["week"] >= since]
        unpaid = [p for p in recent if not p["declared_deal"]]
        who = pipeline.voices(unpaid)
        clips = {}
        for p in recent:
            clips.setdefault(int(p["clip"], 16), []).append(p)
        main = max(clips, key=lambda c: len(clips[c]), default=0)
        copies = sum(len(v) for c, v in clips.items()
                     if (c ^ main).bit_count() <= pipeline.SAME_CLIP_BITS)
        biggest = {}
        for p in sorted(recent, key=lambda p: -int(p["followers"])):
            biggest.setdefault(p["account"], False)
            biggest[p["account"]] |= bool(p["declared_deal"])
            if len(biggest) > 11:
                break
        top = list(biggest.values())[:11]
        return {"posts": len(recent), "people_4w": len(set(who.values())), "copies": copies,
                "deals": len(recent) - len(unpaid), "big": len(top), "big_paid": sum(top),
                "since": since}

    def _loud_reason(self, f):
        """Many posts or much talk, and nothing new or few people behind it."""
        m, c, lim = f["m"], f["crowd"], self.limits
        if c["posts"] >= LOUD_POSTS and c["posts"] >= REPEATS_MAKE_IT_LOUD * c["people_4w"]:
            return (f"{c['posts']:,} posts, but {c['copies']:,} repeat one video, and "
                    f"{c['big_paid']} of the {c['big']} biggest accounts were paid.")
        if (rules.at_least(m["people"], lim.people) and rules.at_least(m["growth"], lim.growth)
                and not rules.at_least(m["season"], lim.season)):
            size = ("this year is no bigger than last year" if m["season"] < 1.15 else
                    f"this year is only {m['season']:.1f} times last year")
            text = f"It comes back every winter, and {size}"
            if (f["left_out"].get("price_cut")
                    and f["left_out"]["plain_growth"] >= lim.sales
                    and not rules.at_least(m["sales_growth"], lim.sales)):
                text += "; the sales jump was a half-price week"
            return text + "."
        return None

    def _why_not(self, f, level):
        m, lim = f["m"], self.limits
        got = rules.checks(m, lim)
        if not got["posting"]:
            if not rules.at_least(m["people"], lim.people):
                return (f"{m['people']:.0f} people a week are posting; the rule asks for "
                        f"{lim.people:.0f}.")
            return "The number of people posting is not growing faster than the site."
        if level >= 2 and not got["searching"]:
            if m["search_growth"] is None:
                return "Too few searches to show."
            return (f"Searches grew {m['search_growth']:.1f} times; the rule asks for "
                    f"{lim.search:.1f} times.")
        if m["sales_growth"] is None:
            return "No store sales to compare yet."
        change = (m["sales_growth"] - 1) * 100
        return (f"Store sales of {f['trend']['item']} changed by {change:+.0f}%; the rule asks "
                f"for +{(lim.sales - 1) * 100:.0f}%.")

    def sort(self, level):
        worth, waiting, loud = [], [], []
        for tid, f in self.facts.items():
            if f["loud"]:
                loud.append(tid)
            elif rules.passes(f["m"], level, self.limits):
                worth.append(tid)
            else:
                waiting.append(tid)

        def strength(tid):
            a = self.facts[tid]["alike"]
            share = a["still_selling"] / a["alike"] if a["enough"] else 0.5
            return (share, self.facts[tid]["m"]["growth"])

        worth.sort(key=strength, reverse=True)
        return worth, waiting, loud

    def _words(self, ids):
        """The two sentences of each shown card: the gateway's, the recorded, or a plain rule's."""
        trends = [self.facts[i]["trend"] for i in ids]
        live = model.ask(model.card_prompt(trends, self.samples)) if ids else {}
        out = {}
        for t in trends:
            own = {pid for pid, tid in self.placed.items() if tid == t["id"]}
            plain = {"does": f"People are posting about {t['meaning']}.",
                     "toy": f"A starter kit for {t['meaning']}."}
            out[t["id"]] = {}
            for key in ("does", "toy"):
                for source, answers in (("live", live), ("recorded", self.recorded)):
                    entry = answers.get(t["id"])
                    sentence = entry.get(key) if isinstance(entry, dict) else None
                    if model.problem(sentence, own) is None:
                        out[t["id"]][key] = {"text": sentence["text"], "by": source,
                                             "posts": sentence["posts"]}
                        break
                else:
                    out[t["id"]][key] = {"text": plain[key], "by": "rule", "posts": []}
        return out

    def card(self, tid, words):
        f = self.facts[tid]
        t, m, a, c, cash = f["trend"], f["m"], f["alike"], f["crowd"], f["money"]
        posts_to = day(m["posts_to"] + dt.timedelta(days=6))
        evidence = [{"what": "People posting",
                     "figure": f"{m['people']:.0f} a week, was {m['people_before']:.0f}",
                     "when": f"4 weeks to {posts_to}; {c['deals']} paid or gifted posts left out"}]
        if m["search"] is None:
            evidence.append({"what": "Searches", "figure": "too few to show",
                             "when": f"to {posts_to}"})
        else:
            before = (f"was {m['search_before']:.1f}" if m["search_before"] is not None
                      else "too few to show before")
            evidence.append({
                "what": f"Searches for “{t['search_term']}”",
                "figure": f"{m['search']:.1f} times those for “{pipeline.WORD}”, {before}",
                "when": f"4 weeks to {posts_to}"})
        if m["sales"] is not None:
            evidence.append({
                "what": f"Store sales of {t['item']}",
                "figure": f"{m['sales']:.1f} a store a week, was {m['sales_before']:.1f}",
                "when": f"4 weeks to {day(m['sales_to'] + dt.timedelta(days=6))} "
                        "(sales arrive ten days late); normal price only, in stores that had it "
                        "before, empty shelves left out"})
        if f["rank"]:
            evidence.append({
                "what": f"Online shop rank, {t['item']}",
                "figure": f"no. {f['rank'][-1]:,} among toys, was no. {f['rank'][-5]:,}",
                "when": f"week to {posts_to}; shown, not used by the rule"})
        if a["enough"]:
            share = a["still_selling"] / a["alike"]
            lean = ("More likely alive than not" if share > 0.5 else
                    "More often over than alive" if share >= 0.25 else "Likely over by then")
            alive = (f"{lean}: {a['still_selling']} of {a['alike']} past trends with a curve like "
                     "this still sold, on that day, at least half as much extra as in their best "
                     "week.")
        else:
            alive = f"Too few to tell: only {a['alike']} past trends looked like this one."
        n = test_size(cash["upfront"])
        lead = round(2 * math.sqrt(n))
        due = self.morning + dt.timedelta(days=11)
        goal = (f"earn back {money(cash['upfront'])} of tools and test with "
                f"{cash['payback_pieces']:,} pieces" if cash["payback_pieces"] else
                "no number of pieces earns the tools back at this price")
        return {
            "name": t["name"],
            "does": words["does"], "toy": words["toy"], "evidence": evidence,
            "make": "to be made as " + model.MAKES[t["kind"]],
            "posts": list(dict.fromkeys(self.texts[i] for k in ("does", "toy")
                                        for i in words[k]["posts"])),
            "landed": money(cash["landed"]), "price": money(cash["price"]),
            "stays": money(cash["stays"]),
            "costs": [{"part": k, "amount": money(v)} for k, v in cash["parts"].items()],
            "maker_gets": money(cash["maker_gets"]), "first_run": f"{cash['first_run']:,}",
            "goal": goal,
            "shelf": day(f["shelf"], year=True), "weeks_to_shelf": f["lead"], "alive": alive,
            "shelf_from": "design, tools, production, laboratory test, sea voyage and into shops"
            + (f"; {round(f['holiday'] / 7)} weeks of it wait for the factory’s holiday closure"
               if f["holiday"] else ""),
            "owner": f"{t['owner']}, {t['team']}",
            "step": f"drawing and buyers’ test by {day(due, weekday=True)}",
            "test": (f"Show it to adults who buy toys: half see the new idea, half a toy we "
                     f"already sell at the same price. Count presses on Reserve. Stop and go on "
                     f"with the idea when it leads by {lead}. Stop without a winner at {n} "
                     f"presses in all."),
            "test_check": (f"In 2,000 made-up tests where both were liked the same, this rule "
                           f"wrongly called a winner {false_winners(n)} times (about 5 in 100 is "
                           f"expected)."),
            "curve": {"people": [r["people"] for r in f["weekly"]],
                      "buying": [round(r["units"], 2) for r in f["units"]],
                      "first_week": day(f["weekly"][0]["week"]),
                      "shelf_in_weeks": f["lead"]},
        }

    def counted(self, level):
        lead = self.settings["typical_weeks_to_shelf"]
        return past.count(self.past, self.past_views, level, self.limits, "count", lead)

    def backtest_line(self, level):
        k = self.counted(level)
        ahead = (f"was {k['weeks_ahead']} weeks ahead of the peak (the middle case)"
                 if k["weeks_ahead"] is not None else "was never ahead of the peak")
        return (f"On {k['past']} past invented trends this rule found {k['found']} of the "
                f"{k['sold']} that later sold, put {k['wrong']} on the page that did not, and "
                f"{ahead}.",
                f"For {k['over_by_shelf_day']} of the {k['found']} found, a toy taking "
                f"{self.settings['typical_weeks_to_shelf']} weeks (the usual time) "
                "would have reached the shelf after the extra sales had fallen below half.")

    def model_line(self):
        right = sum(self.placed.get(h["post"], "none") == h["trend"] for h in self.hand)
        return right, len(self.hand)

    def page(self, level: int) -> dict:
        worth, waiting, loud = self.sort(level)
        shown = worth[:SHOWN]
        words = self._words(shown)
        cards = [self.card(i, words[i]) for i in shown]
        n = NUMBERS
        top = (f"{n[len(worth)]} of {len(self.facts)} "
               f"{'is' if len(worth) == 1 else 'are'} worth a toy. "
               f"{n[len(waiting)]} need{'s' if len(waiting) == 1 else ''} more time. "
               f"{n[len(loud)]} {'is' if len(loud) == 1 else 'are'} only loud.")
        empty = None
        if len(cards) < SHOWN:
            place = ["first", "second", "third"][len(cards)]
            empty = f"No {place} one today: nothing else has the evidence."
        more = None
        if len(worth) > SHOWN:
            names = ", ".join(self.facts[i]["trend"]["name"] for i in worth[SHOWN:])
            more = f"Also passing, but only three go on the page: {names}."
        by = {c[k]["by"] for c in cards for k in ("does", "toy")}
        right, total = self.model_line()
        who = []
        if "live" in by:
            who.append("Sentences on the cards: a language model, just now, checked by code.")
        if "recorded" in by or "live" not in by:
            who.append("These are recorded answers of a Claude model.")
        if "rule" in by:
            who.append("Where its sentence was refused, a plain rule wrote it.")
        who.append(f"Of {total} posts sorted by hand it put {right} under the right trend.")
        line, late = self.backtest_line(level)
        out = {
            "level": level, "level_name": LEVELS[level], "date": day(self.morning, True, True),
            "sentence": top, "cards": cards, "empty": empty, "more": more,
            "loud": [{"name": self.facts[i]["trend"]["name"], "reason": self.facts[i]["loud"]}
                     for i in loud],
            "waiting": [{"name": self.facts[i]["trend"]["name"],
                         "reason": self._why_not(self.facts[i], level)} for i in waiting],
            "counted": line, "late": late, "model_note": " ".join(who),
        }
        out["text"] = page_text(out)
        return out


def page_text(p: dict) -> str:
    lines = [f"Toy trends, {p['date']}", p["sentence"],
             f"Proof asked: {p['level_name'].lower()}.", ""]
    for i, c in enumerate(p["cards"], 1):
        lines += [f"{i}. {c['name']}", c["does"]["text"]]
        lines += [f"   {e['what']}: {e['figure']} ({e['when']})" for e in c["evidence"]]
        lines += [f"   Toy idea: {c['toy']['text']}",
                  f"   Cost to make and land {c['landed']}, shop price {c['price']}, "
                  f"stays with the maker {c['stays']} a piece",
                  f"   Earliest on the shelf {c['shelf']}. {c['alive']}",
                  f"   Owner {c['owner']}: {c['step']}. Aim: {c['goal']}.", ""]
    if p["empty"]:
        lines += [p["empty"], ""]
    lines += [f"Only loud: {x['name']}. {x['reason']}" for x in p["loud"]]
    lines += ["", p["counted"], p["late"], "All trends, figures and people here are made up."]
    return "\n".join(lines)

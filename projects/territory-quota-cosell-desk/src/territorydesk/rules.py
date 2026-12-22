from itertools import combinations

from .data import CLOSED_WON, COMPETITORS, MEETING_SLOTS, PARTNERS, QUARTER, TARGET, WEEKS_LEFT

# stage: (win probability, weeks still needed to sign, meetings still needed)
STAGES = {"Discover": (0.10, 14, 8), "Qualify": (0.25, 10, 7), "Proof": (0.50, 6, 5), "Proposal": (0.70, 3, 3)}


class Refused(ValueError):
    pass


def blocked_reason(a):
    weeks = STAGES[a["stage"]][1]
    if a["slipped"]:
        return "Moved to next quarter"
    if weeks > WEEKS_LEFT:
        return f"Needs about {weeks} weeks, only {WEEKS_LEFT} left"
    d = a["delivery"]
    if d and d["slipping"] and not d["recovered"]:
        return "Fix the late go-live before asking for more"
    return None


def plan(accounts):
    """Pick the deals with the highest weighted value that fit the meeting slots and partner capacity."""
    open_deals = [a for a in accounts if not blocked_reason(a)]
    best, best_key = (), (0.0, 0)
    for n in range(1, len(open_deals) + 1):
        for pick in combinations(open_deals, n):
            meetings = sum(STAGES[a["stage"]][2] for a in pick)
            if meetings > MEETING_SLOTS:
                continue
            if any(sum(a["partner"] == p for a in pick) > PARTNERS[p]["capacity"] for p in PARTNERS):
                continue
            key = (sum(a["value"] * STAGES[a["stage"]][0] for a in pick), -meetings)
            if key > best_key:
                best, best_key = pick, key
    return [a["id"] for a in best]


def business_case(a):
    hours = round(a["monthly_volume"] * a["minutes_each"] * 12 / 60)
    # assume 70% of the handling time is automated
    saving = round(hours * 0.7 * a["hourly_cost"])
    return {"hours_per_year": hours, "saving_per_year": saving, "payback_months": round(a["value"] / saving * 12, 1)}


def briefs(a):
    c = business_case(a)
    rival_en, rival_zh, answer_en, answer_zh = COMPETITORS[a["competitor"]]
    partner = PARTNERS[a["partner"]]["name"]
    en = [
        f"{a['name']} spends about {c['hours_per_year']:,} hours a year on {a['pain']}.",
        f"Automating 70% of that work is worth about NT${c['saving_per_year']:,} a year.",
        f"At NT${a['value']:,}, the cost is recovered in about {c['payback_months']} months.",
        f"{partner} would deliver it.",
        "Our ask: a 45-minute working session with your process owner in the next two weeks.",
    ]
    zh = [
        f"{a['name_zh']}每年約花 {c['hours_per_year']:,} 小時處理{a['pain_zh']}。",
        f"將其中 70% 自動化，每年約可節省新台幣 {c['saving_per_year']:,} 元。",
        f"以新台幣 {a['value']:,} 元的投資計算，約 {c['payback_months']} 個月回收。",
        f"導入工作由 {partner} 負責。",
        "我們希望在兩週內，與貴公司的流程負責人進行一場 45 分鐘的工作會議。",
    ]
    return {"en": en, "zh": zh, "competitor_en": f"Also looking at {rival_en}. {answer_en}",
            "competitor_zh": f"同時在評估：{rival_zh}。{answer_zh}"}


def assign(accounts, account, partner_id):
    partner = PARTNERS.get(partner_id)
    if not partner:
        raise Refused("Unknown partner")
    if account["industry"] not in partner["industries"]:
        raise Refused(f"{partner['name']} has not delivered in {account['industry'].lower()}")
    booked = [a for a in accounts if a["id"] in plan(accounts) and a["partner"] == partner_id and a is not account]
    if account["id"] in plan(accounts) and len(booked) >= partner["capacity"]:
        raise Refused(f"{partner['name']} has no free delivery team this quarter")
    account["partner"] = partner_id


def view(accounts):
    chosen = plan(accounts)
    rows = []
    for a in accounts:
        probability = STAGES[a["stage"]][0]
        rows.append({**a, "probability": probability, "in_plan": a["id"] in chosen,
                     "blocked": blocked_reason(a), "meetings": STAGES[a["stage"]][2],
                     "case": business_case(a), "brief": briefs(a)})
    rows.sort(key=lambda r: (not r["in_plan"], -r["value"] * r["probability"]))
    weighted = round(sum(r["value"] * r["probability"] for r in rows if r["in_plan"]))
    partners = [{"id": key, **p, "planned": [r["name"] for r in rows if r["in_plan"] and r["partner"] == key],
                 "pipeline": sum(r["value"] for r in rows if r["partner"] == key and not r["slipped"]),
                 "late": [r["name"] for r in rows if r["partner"] == key and r["delivery"]
                          and r["delivery"]["slipping"] and not r["delivery"]["recovered"]]}
                for key, p in PARTNERS.items()]
    return {"quarter": QUARTER, "target": TARGET, "closed": CLOSED_WON, "forecast": CLOSED_WON + weighted,
            "gap": max(TARGET - CLOSED_WON - weighted, 0),
            "if_all_plan_wins": CLOSED_WON + sum(r["value"] for r in rows if r["in_plan"]),
            "meetings_used": sum(r["meetings"] for r in rows if r["in_plan"]), "meeting_slots": MEETING_SLOTS,
            "weeks_left": WEEKS_LEFT, "accounts": rows, "partners": partners}

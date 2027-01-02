"""The same cash, worked a second way: one running balance, walked month by month, with no code shared with the engine
except the count of real buyers."""

from buyercash import engine

PICK = {"early": 0, "usual": 1, "late": 2}


def cash_by_month(data, kind, price, case):
    a, k = data.assumptions, data.assumptions["kinds"][kind]
    waiting = [b.by_month for b in engine.buyers(data, kind, price)]
    running = []  # months of work left on each open trial, and the month it ended
    fees = []  # months in which a trial fee arrives
    ended = []  # months in which a trial finished
    balance, trail = a["cash"], []
    earliest = k["sign"][PICK[case[0]]]
    if k["quick_purchase_rule"] and price > a["quick_purchase_limit"]:
        earliest += a["longer_way_extra_months"]
    follow_on = kind != "office" or (a["office_prototype_competed"] and a["office_prototype_finished_successfully"])
    held_until = 0
    for now in range(1, a["months"] + 1):
        calendar_month = (int(a["first_month"][5:]) - 1 + now - 1) % 12 + 1
        while waiting and now >= earliest and len(running) < a["trials_at_once"] and now >= held_until:
            if now > waiting[0]:
                waiting.pop(0)
                continue
            if k["government"] and case[0] == "late" and calendar_month >= 10:
                held_until = now + (12 - calendar_month) + a["late_budget_waits_until_month"]
                break
            waiting.pop(0)
            length = k["trial"][PICK[case[1]]]
            running.append(length)
            if k["trial_paid_after"] is None:
                fees.append(now)
            else:
                fees.append(now + length - 1 + k["trial_paid_after"])

        balance -= a["team_cost_month"]
        if now <= k["setup_months"]:
            balance -= k["setup_cost"] // k["setup_months"]
        balance -= a["trial_cost_month"] * len(running)
        balance += price * fees.count(now)

        for finished in ended if follow_on else []:
            age = now - (finished + 1 + k["license"][PICK[case[2]]])
            if age < 0:
                continue
            kept = k["stay_second_year"]
            balance -= int(a["license_support_month"] * (1 if age < 12 else kept))
            if k["license_paid"] == "monthly":
                if age > 0:
                    balance += int(k["license_year"] * (1 if age <= 12 else kept)) // 12
            else:
                late = 2 if k["license_paid"] == "ahead_60_days" else 0
                if age >= late and (age - late) % 12 == 0:
                    balance += int(k["license_year"] * (1 if age == late else kept))

        trail.append(balance)
        ended += [now] * running.count(1)
        running = [left - 1 for left in running if left > 1]
    return trail

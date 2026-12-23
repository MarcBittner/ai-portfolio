"""Site sizing, speed to compute, forecast evidence and pricing authority. All planning figures are invented."""
from math import floor

from .data import ELEMENTS

PLAN = {
    "module_it_mw": 8.0, "pue": 1.2, "kw_per_gpu": 1.5, "module_price_musd": 260.0,
    "factory_months": 6, "install_months": 1, "campus_months": 30, "campus_after_power_months": 18,
    "gpu_hour_usd": 2.10, "utilisation": 0.75,
}
HOURS = 730
CATEGORIES = ["Unqualified", "Pipeline", "Best case", "Commit"]
WEIGHT = {"Unqualified": 0.0, "Pipeline": 0.10, "Best case": 0.35, "Commit": 0.80}
NEEDS_BEST = ("pain", "champion", "metrics", "economic_buyer", "decision_criteria")


def sizing(site: dict, modules: int, gpu_hour_usd: float = PLAN["gpu_hour_usd"]) -> dict:
    module_mw = PLAN["module_it_mw"] * PLAN["pue"]
    gpus = floor(PLAN["module_it_mw"] * 1000 / PLAN["kw_per_gpu"])
    revenue = gpus * HOURS * PLAN["utilisation"] * gpu_hour_usd / 1e6
    power = module_mw * HOURS * PLAN["utilisation"] * site["usd_mwh"] / 1e6
    margin = modules * (revenue - power)
    factory = max(PLAN["factory_months"], site["ready_months"]) + PLAN["install_months"]
    campus = max(PLAN["campus_months"], site["ready_months"] + PLAN["campus_after_power_months"])
    capex = modules * PLAN["module_price_musd"]
    return {
        "fits": floor(site["mw"] / module_mw), "module_mw": round(module_mw, 1), "gpus": gpus * modules,
        "mw_used": round(modules * module_mw, 1), "factory_months": factory, "campus_months": campus,
        "months_saved": campus - factory, "monthly_margin_musd": round(margin, 1),
        "earlier_margin_musd": round(margin * (campus - factory)),
        "payback_months": round(capex / margin) if margin > 0 else None,
    }


def supported(account: dict) -> str:
    state = {k: v["status"] for k, v in account["meddpicc"].items()}
    if all(s == "confirmed" for s in state.values()) and account["site"]["ready_months"] <= 12:
        return "Commit"
    if all(state[k] == "confirmed" for k in NEEDS_BEST):
        return "Best case"
    if state["pain"] != "missing" and state["champion"] != "missing":
        return "Pipeline"
    return "Unqualified"


def next_steps(account: dict) -> list[dict]:
    steps = [{"element": k, "owner": ELEMENTS[k][1], "action": ELEMENTS[k][2]}
             for k, v in account["meddpicc"].items() if v["status"] != "confirmed"]
    if account["site"]["ready_months"] > 12:
        steps.insert(0, {"element": "", "owner": "Customer Engineer",
                         "action": "Power is more than 12 months out: confirm a date before this can be committed"})
    order = list(NEEDS_BEST)
    return sorted(steps, key=lambda s: order.index(s["element"]) if s["element"] in order else len(order))


def deal(account: dict) -> dict:
    list_price = account["modules"] * PLAN["module_price_musd"]
    discount = account["discount"]
    approver = ("Account Executive" if discount <= 5 else
                "Sales leadership" if discount <= 12 else "Chief executive and finance")
    fits = sizing(account["site"], account["modules"])["fits"]
    blocker = (f"The site's {account['site']['mw']} MW holds {fits} modules, not {account['modules']}"
               if account["modules"] > fits else "")
    return {"list_musd": round(list_price), "value_musd": round(list_price * (1 - discount / 100), 1),
            "approver": approver, "blocker": blocker}


def view(account: dict) -> dict:
    support = supported(account)
    d = deal(account)
    return {**account, "supported": support, "deal": d, "sizing": sizing(account["site"], account["modules"]),
            "overcalled": CATEGORIES.index(account["call"]) > CATEGORIES.index(support),
            "weighted_musd": round(d["value_musd"] * WEIGHT[support], 1), "next_steps": next_steps(account)}


def forecast(views: list[dict]) -> dict:
    def total(key: str, category: str) -> float:
        return round(sum(v["deal"]["value_musd"] for v in views if v[key] == category), 1)

    return {"called_commit_musd": total("call", "Commit"), "supported_commit_musd": total("supported", "Commit"),
            "weighted_musd": round(sum(v["weighted_musd"] for v in views), 1),
            "overcalled": sum(v["overcalled"] for v in views), "accounts": len(views)}

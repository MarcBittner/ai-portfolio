TARGET = 0.99
SHORT, LONG, PAGE_AT = 10, 60, 14.4


def burn(lag: list[int], slo_s: int, at: int) -> dict:
    def rate(w: int) -> float:
        seg = lag[max(0, at - w + 1): at + 1]
        return round(sum(1 for x in seg if x > slo_s) / len(seg) / (1 - TARGET), 1)
    bad = sum(1 for x in lag[: at + 1] if x > slo_s)
    spent = bad / (at + 1) / (1 - TARGET)
    s, lo = rate(SHORT), rate(LONG)
    action = "page" if s >= PAGE_AT and lo >= PAGE_AT else ("ticket" if lo >= 1 else "none")
    return {"burn_short": s, "burn_long": lo, "budget_spent_pct": min(100, round(spent * 100)), "action": action}


def evaluate(sim: dict, at: int = 45) -> list[dict]:
    rows = []
    paged = sum(1 for t in sim["tenants"] if burn(sim["lag"][t["tenant"]], t["slo_s"], at)["action"] == "page")
    for t in sim["tenants"]:
        b = burn(sim["lag"][t["tenant"]], t["slo_s"], at)
        owner = t["team"]
        why = ("its own burst, contained: page this team, the others are unaffected" if t["tenant"] == sim["noisy"] and b["action"] == "page" and paged == 1
               else "the source of the burst, and it took the shared pool down with it" if t["tenant"] == sim["noisy"] and b["action"] == "page"
               else "queued behind another tenant's burst: the platform pool is the cause, not this team" if b["action"] == "page"
               else "within objective")
        rows.append({"tenant": t["tenant"], "owner": owner, **b, "why": why})
    return rows


def incident(sim: dict) -> dict:
    pages = [r for r in evaluate(sim) if r["action"] == "page"]
    noisy = sim["noisy"]
    return {"paged": [r["tenant"] for r in pages], "blast_radius": len(pages),
            "diagnosis": ("isolated: only the noisy tenant breaches" if [r["tenant"] for r in pages] == [noisy]
                          else "shared pool: one tenant's burst breaches every tenant's objective" if len(pages) > 1 else "no breach")}

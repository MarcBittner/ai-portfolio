from gatedesk.models import Bet, Evidence, People, Portfolio, Service, Team


def evidence(**k):
    base = dict(
        owner_signed=True, active_users=50, target_users=100, before=10, after=5, cases=40, on_gateway=True
    )
    return Evidence(**(base | k))


def bet(id="a", **k):
    base = dict(
        id=id, name=id.upper(), asks="transfer", hub="West", data="any", benefit_k=1200, uses_per_month=0,
        cost_per_use=0, target_pct=30, better="lower", extension_used=False, build=People(eng=2), months=3,
        run=People(), trial=People(eng=1), needs=[], evidence=evidence(),
    )
    return Bet(**(base | k))


def folio(bets, services=(), west=(4, 2, 2), east=(0, 0, 0), **k):
    def team(t):
        return Team(have=People(eng=t[0], plat=t[1], qual=t[2]), running=People())

    return Portfolio(bets=bets, services=list(services), teams={"West": team(west), "East": team(east)}, **k)


def service(id="audit", **k):
    base = dict(id=id, name=id, live=False, build=People(plat=2), months=2, run=People(),
                own_build=People(plat=1), own_months=1, own_run=People(plat=1))
    return Service(**(base | k))

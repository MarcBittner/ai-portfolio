"""An invented commerce and AI practice."""
from .practice import Practice, Proposal, Role, Running

ARCH, ENG, DATA, STRAT = "Solution architect", "Commerce engineer", "Data and AI engineer", "Strategist"


def _hours(arch: float, eng: float, data: float, strat: float) -> dict[str, float]:
    return {ARCH: arch, ENG: eng, DATA: data, STRAT: strat}


def sample_practice() -> Practice:
    return Practice(
        margin_floor=35,
        roles=[Role(name=ARCH, people=3, hours=30, cost=115, contractor_rate=240, contractor_hours=0),
               Role(name=ENG, people=8, hours=30, cost=75, contractor_rate=130, contractor_hours=80),
               Role(name=DATA, people=4, hours=30, cost=90, contractor_rate=170, contractor_hours=40),
               Role(name=STRAT, people=4, hours=30, cost=80, contractor_rate=140, contractor_hours=20)],
        running=[Running(name="Storefront care plan", hours=_hours(10, 60, 0, 0), weeks_left=26),
                 Running(name="Marketplace launch", hours=_hours(30, 80, 0, 20), weeks_left=6),
                 Running(name="Customer data platform rollout", hours=_hours(20, 0, 60, 20), weeks_left=10)],
        proposals=[
            Proposal(name="Omnichannel replatform", fee=690_000, hours=_hours(1200, 2800, 200, 600), weeks=20,
                     earliest=3, latest=7),
            Proposal(name="B2B ordering portal", fee=360_000, hours=_hours(360, 1200, 0, 120), weeks=12,
                     earliest=5, latest=14),
            Proposal(name="Marketing stack consolidation", fee=280_000, hours=_hours(300, 200, 300, 400), weeks=10,
                     earliest=5, latest=12),
            Proposal(name="Product content AI pipeline", fee=210_000, hours=_hours(200, 200, 500, 0), weeks=10,
                     earliest=1, latest=8),
            Proposal(name="Retail media reporting agent", fee=190_000, hours=_hours(160, 0, 480, 80), weeks=8,
                     earliest=1, latest=10),
            Proposal(name="Agentic shopping pilot", fee=150_000, hours=_hours(240, 160, 320, 0), weeks=8,
                     earliest=3, latest=16),
            Proposal(name="Loyalty app refresh", fee=118_000, hours=_hours(90, 900, 0, 90), weeks=9,
                     earliest=1, latest=12),
        ])

"""An invented operator of data centers, one week before its steering committee."""
from datetime import UTC, date, datetime, timedelta

from .model import Agenda

PROCESSES = [
    ("Customer tickets", 62_000, 48), ("Quotes and proposals", 21_000, 72), ("Contract review", 9_000, 95),
    ("Security alert triage", 17_500, 68), ("Power billing checks", 14_000, 55),
    ("Remote hands work orders", 40_000, 52), ("Meetings and notes", 30_000, 60), ("Staff questions", 8_000, 45),
]


def sample(today: date | None = None) -> Agenda:
    today = today or datetime.now(UTC).date()

    def past(days):
        return (today - timedelta(days=days)).isoformat()

    asks = [
        dict(id="AI-1", name="Ticket answer assistant", pillar="AI", sponsor="Customer Operations",
             owner="VP Customer Operations", stage="pilot", evidence="measured", process="Customer tickets",
             capability="Answer drafting", saving_pct=32, adoption_pct=70, cash_pct=65, claimed=1_450_000,
             run_cost=96_000, cost=140_000, security=11, data=12, ai=24, legal=4, needs=["DATA-1"]),
        dict(id="AI-2", name="Portal support bot", pillar="AI", sponsor="Customer Success",
             owner="Director Customer Success", stage="pilot", evidence="no_baseline", process="Customer tickets",
             capability="Answer drafting", saving_pct=25, adoption_pct=45, cash_pct=50, claimed=1_200_000,
             run_cost=110_000, cost=95_000, security=10, data=8, ai=16, legal=4),
        dict(id="AI-3", name="Proposal writer", pillar="AI", sponsor="Sales", owner="Chief Revenue Officer",
             stage="pilot", evidence="estimate", process="Quotes and proposals", capability="Document drafting",
             saving_pct=40, adoption_pct=80, cash_pct=10, other_cash=900_000, cash_source="", claimed=2_400_000,
             run_cost=180_000, cost=210_000, security=13, data=10, ai=26, legal=8, exit_date=past(23)),
        dict(id="DATA-1", name="Customer record clean-up", pillar="Data", sponsor="Data", owner="Director Data",
             stage="idea", evidence="estimate", claimed=0, cost=85_000, security=2, data=26, ai=0, legal=1),
        dict(id="AI-4", name="Contract clause reader", pillar="AI", sponsor="Legal", owner="General Counsel",
             stage="pilot", evidence="measured", process="Contract review", capability="Document reading",
             saving_pct=30, adoption_pct=75, cash_pct=0, other_cash=265_000, cash_source="Outside counsel retainer",
             claimed=480_000, run_cost=60_000, cost=70_000, security=10, data=4, ai=12, legal=9),
        dict(id="SEC-1", name="Access review evidence", pillar="Security", sponsor="Security",
             owner="Director Security", stage="idea", evidence="estimate", claimed=120_000, cost=40_000,
             security=12, data=6, ai=0, legal=2, must_do="audit finding, due this quarter"),
        dict(id="SEC-2", name="Alert triage assistant", pillar="Security", sponsor="Security",
             owner="Security Operations Manager", stage="pilot", evidence="measured", process="Security alert triage",
             capability="Triage", saving_pct=35, adoption_pct=85, cash_pct=55, claimed=520_000, run_cost=58_000,
             cost=60_000, security=4, data=9, ai=14, legal=0),
        dict(id="AI-5", name="Power billing check", pillar="AI", sponsor="Finance", owner="Controller", stage="pilot",
             evidence="measured", process="Power billing checks", capability="Anomaly check", saving_pct=20,
             adoption_pct=90, cash_pct=0, other_cash=310_000, cash_source="", claimed=640_000, run_cost=45_000,
             cost=75_000, security=6, data=18, ai=15, legal=1, needs=["DATA-1"]),
        dict(id="AI-6", name="Invoice matching bot", pillar="AI", sponsor="Accounts Payable", owner="Controller",
             stage="idea", evidence="estimate", other_cash=230_000, cash_source="Invoice scanning licence",
             claimed=350_000, run_cost=30_000, cost=24_000, security=4, data=5, ai=10, legal=1),
        dict(id="DATA-2", name="Shared document reader", pillar="Data", sponsor="Data", owner="Director Data",
             stage="pilot", evidence="no_baseline", other_cash=230_000, cash_source="Invoice scanning licence",
             claimed=300_000, run_cost=20_000, cost=35_000, security=4, data=11, ai=8, legal=2),
        dict(id="AI-7", name="Remote hands scheduler", pillar="AI", sponsor="Site Operations",
             owner="VP Site Operations", stage="idea", evidence="estimate", process="Remote hands work orders",
             capability="Scheduling", saving_pct=22, adoption_pct=80, cash_pct=60, claimed=1_100_000,
             run_cost=70_000, cost=30_000, security=5, data=9, ai=14, legal=1),
        dict(id="AI-8", name="Meeting notes for everyone", pillar="AI", sponsor="Human Resources",
             owner="VP People", stage="live", evidence="measured", process="Meetings and notes",
             capability="Notes", saving_pct=28, adoption_pct=60, cash_pct=0, claimed=900_000, run_cost=165_000,
             cost=80_000, security=3, data=0, ai=2, legal=3),
        dict(id="AI-9", name="Staff policy answers", pillar="AI", sponsor="Human Resources", owner="VP People",
             stage="pilot", evidence="estimate", process="Staff questions", capability="Answer drafting",
             saving_pct=30, adoption_pct=50, cash_pct=20, other_cash=40_000, claimed=210_000, run_cost=24_000,
             cost=30_000, security=3, data=3, ai=6, legal=3, exit_date=past(104)),
        dict(id="AI-10", name="Capacity report writer", pillar="AI", sponsor="Site Operations", owner="", stage="idea",
             evidence="estimate", other_cash=90_000, cash_source="Report contractor", claimed=180_000,
             run_cost=12_000, cost=15_000, security=2, data=6, ai=7, legal=0),
    ]
    return Agenda.model_validate({
        "asks": asks, "processes": [{"name": n, "hours": h, "rate": r} for n, h, r in PROCESSES],
        "capacity": {"security": 42, "data": 80, "ai": 90, "legal": 24, "funds": 520_000}})

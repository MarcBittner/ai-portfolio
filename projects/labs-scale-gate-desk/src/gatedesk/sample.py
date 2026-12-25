"""Ten invented AI bets of an invented medicine maker. Money in thousands of dollars."""

from .models import Bet, Evidence, People, Portfolio, Rules, Service, Team


def P(eng=0, plat=0, qual=0):  # noqa: N802
    return People(eng=eng, plat=plat, qual=qual)


BETS = [
    Bet(id="study-reports", name="Study report drafting", process="Medical writing", asks="scale", hub="West",
        benefit_k=5200, uses_per_month=2400, cost_per_use=9, metric="Days per first draft", target_pct=30,
        build=P(4, 1, 2), months=4, run=P(1, 0, 0.5), trial=P(1), needs=["doc-search"],
        update="Everyone who sees the demo loves it, and two vice presidents have asked for the global rollout. "
               "Last week 34 of the 140 target writers used it. First drafts went from 18 days to 11 days on 41 reports. "
               "The head of medical writing signed for the benefit. All model calls go through the gateway."),
    Bet(id="safety-intake", name="Safety case intake", process="Drug safety", asks="transfer", hub="West", data="West",
        benefit_k=4300, uses_per_month=9000, cost_per_use=1.2, metric="Minutes per case", target_pct=35,
        build=P(3, 1, 2), months=4, run=P(1, 0, 0.5), trial=P(1), needs=["audit-trail"],
        update="28 of the 52 target case processors work with it every week. Intake fell from 46 minutes to 27 minutes "
               "on 310 cases. The head of case processing signed for the benefit. Calls run through the gateway."),
    Bet(id="batch-review", name="Batch record review", process="Manufacturing quality", asks="transfer", hub="East",
        data="East", benefit_k=3700, uses_per_month=420, cost_per_use=14, metric="Hours per batch record", target_pct=40,
        build=P(2, 1, 2), months=4, run=P(1, 0, 0.5), trial=P(1), needs=["audit-trail"],
        update="Review time went from 22 hours to 12 hours on 64 batch records. 17 of the 30 target reviewers use it "
               "each week. The site quality head signed for the benefit. All calls go through the gateway."),
    Bet(id="deviation-triage", name="Deviation triage", process="Quality operations", asks="scale", hub="East",
        benefit_k=2600, uses_per_month=1500, cost_per_use=3, metric="Days to first assessment", target_pct=35,
        build=P(2, 0, 1), months=3, run=P(0.5, 0, 0.5), trial=P(1), needs=["audit-trail"],
        update="The first site is live. 44 of the 61 target quality leads use it weekly. First assessment went from "
               "6 days to 3 days on 118 deviations. The quality operations lead signed for the benefit. "
               "All calls go through the gateway."),
    Bet(id="med-info", name="Medical information answers", process="Medical affairs", asks="transfer", hub="West",
        benefit_k=2300, uses_per_month=5200, cost_per_use=0.9, metric="Minutes per answer", target_pct=30,
        build=P(2, 1, 1), months=3, run=P(0.5), trial=P(1), needs=["doc-search"],
        update="21 of the 40 target specialists answer with it every week. Time per answer dropped from 55 minutes to "
               "33 minutes on 206 questions. The medical information lead signed for the benefit. "
               "Calls go through the gateway."),
    Bet(id="site-startup", name="Site start-up document check", process="Clinical operations", asks="transfer",
        hub="East", benefit_k=1900, uses_per_month=800, cost_per_use=6, metric="Days to a complete file", target_pct=25,
        build=P(2, 1, 0), months=3, run=P(0.5), trial=P(1), needs=["doc-search"],
        update="A complete file now takes 26 days, from 39 days to 26 days on 48 sites. 33 of the 58 target start-up "
               "specialists use it weekly. The clinical operations lead signed for the benefit. "
               "All calls go through the gateway."),
    Bet(id="trial-feasibility", name="Trial feasibility agent", process="Clinical development", asks="continue",
        hub="East", data="East", benefit_k=3100, uses_per_month=300, cost_per_use=22, metric="Days per feasibility answer",
        target_pct=50, build=P(3, 1, 1), months=4, run=P(1), trial=P(2),
        update="We see a large effect: from 15 days to 4 days on 12 studies. 9 of the 20 target study leads open it "
               "weekly. The head of feasibility signed for the benefit. Calls go through the gateway."),
    Bet(id="call-prep", name="Field visit preparation", process="Commercial", asks="scale", hub="West",
        benefit_k=1600, uses_per_month=30000, cost_per_use=1.9, metric="Minutes per visit plan", target_pct=30,
        build=P(3, 1, 0), months=3, run=P(1), trial=P(1),
        update="Adoption is excellent: 212 of the 320 target field staff use it each week. Preparation fell from "
               "35 minutes to 20 minutes on 1,840 visits. The commercial excellence lead signed for the benefit. "
               "We still use our own vendor key and bypass the gateway."),
    Bet(id="contract-redlines", name="Contract redlining", process="Legal", asks="transfer", hub="West", benefit_k=900,
        uses_per_month=260, cost_per_use=7, metric="Hours per contract", target_pct=30, extension_used=True,
        build=P(2, 1, 0), months=3, run=P(0.5), trial=P(1),
        update="Review went from 9 hours to 8 hours on 84 contracts, and we expect more after the next model. "
               "11 of the 16 target lawyers use it weekly. The head of contracts signed for the benefit. "
               "All calls go through the gateway."),
    Bet(id="literature-watch", name="Literature watch", process="Research", asks="continue", hub="East", benefit_k=700,
        uses_per_month=900, cost_per_use=4, metric="Hours per weekly digest", target_pct=40, extension_used=True,
        build=P(2, 1, 0), months=2, run=P(0.5), trial=P(1),
        update="The digest takes 2 hours now, from 7 hours to 2 hours on 36 digests. 14 of the 25 target scientists "
               "read it weekly. Three teams are interested, but no process owner has signed for the benefit yet. "
               "All calls go through the gateway."),
]

SERVICES = [
    Service(id="audit-trail", name="Audit trail and e-signature", build=P(1, 2, 1), months=2, run=P(0, 0.5),
            own_build=P(1, 1, 0), own_months=1, own_run=P(0, 0.5)),
    Service(id="doc-search", name="Document search with citations", build=P(1, 2), months=2, run=P(0, 0.5),
            own_build=P(1, 1), own_months=1, own_run=P(0, 0.5)),
]


def sample() -> Portfolio:
    from .reader import read_by_rules

    bets = [b.model_copy(update={"evidence": Evidence(**read_by_rules(b.update).evidence)}) for b in BETS]
    return Portfolio(
        bets=bets, services=[s.model_copy() for s in SERVICES], rules=Rules(),
        teams={"West": Team(have=P(12, 4, 4), running=P(3, 1, 1)), "East": Team(have=P(10, 5, 3), running=P(2, 1, 1))},
    )

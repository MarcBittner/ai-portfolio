"""Synthetic seed data: ten deals with call snippets, three buyer personas, a 3,000-item content library."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

TODAY = date(2026, 12, 18)
STAGES = ["Discovery", "Evaluation", "Proposal", "Negotiation", "Closed won"]
COMPETITORS = ["Parallax", "Quillbase"]


@dataclass
class Contact:
    name: str
    role: str
    engaged: bool
    last_touch_days: int


@dataclass
class Snippet:
    id: str
    call: str
    day: date
    speaker: str
    side: str
    text: str


@dataclass
class Deal:
    id: str
    account: str
    amount_k: int
    stage: str
    close_in_days: int
    next_step: str | None
    contacts: list[Contact]
    snippets: list[Snippet]
    locked_reason: str | None = None
    industry: str = ""
    tags: list[str] = field(default_factory=list)

    @property
    def close_date(self) -> date:
        return TODAY + timedelta(days=self.close_in_days)


def _c(name: str, role: str, engaged: bool, days: int) -> Contact:
    return Contact(name, role, engaged, days)


def _s(deal: str, n: int, call: str, days_ago: int, speaker: str, side: str, text: str) -> Snippet:
    return Snippet(f"{deal}.c{n}", call, TODAY - timedelta(days=days_ago), speaker, side, text)


def _deals() -> list[Deal]:
    d: list[Deal] = []

    k = "D-101"
    d.append(Deal(k, "Halcyon Dental Group", 84, "Evaluation", 52, "Send the two-site pricing sheet by Monday",
        [_c("Mara Okafor", "Champion", True, 2), _c("Teo Lindqvist", "Economic buyer", True, 6)],
        [_s(k, 1, "Discovery call", 21, "Mara Okafor", "buyer", "We lose about a day each month reconciling chair-time reports between the two clinics, and I am excited to see this fixed."),
         _s(k, 2, "Demo", 9, "Teo Lindqvist", "buyer", "If the numbers hold on the pilot, I can approve this from my side. Budget was set in October."),
         _s(k, 3, "Demo", 9, "Jordan Ellis", "seller", "Understood. I will send the two-site pricing sheet and a pilot plan.")],
        industry="Healthcare services", tags=["dental", "multi-site"]))

    k = "D-102"
    d.append(Deal(k, "Brightwater Utilities", 212, "Proposal", 35, "Security questionnaire due back Friday",
        [_c("Anil Verma", "Champion", True, 3), _c("Corinne Ba", "Economic buyer", True, 9), _c("Dale Foster", "Technical evaluator", True, 4)],
        [_s(k, 1, "Technical review", 14, "Dale Foster", "buyer", "Our security review needs the SOC 2 report and the penetration test summary before we can take this to the steering group."),
         _s(k, 2, "Proposal walkthrough", 6, "Corinne Ba", "buyer", "The proposal looks right. We need to go live before the regulator audit in February."),
         _s(k, 3, "Proposal walkthrough", 6, "Anil Verma", "buyer", "I love the usage dashboards. The only blocker is the security questionnaire.")],
        industry="Utilities", tags=["security-review", "regulated"]))

    k = "D-103"
    d.append(Deal(k, "Corvane Logistics", 146, "Evaluation", 40, "Joint working session on Dec 22",
        [_c("Ines Duarte", "Champion", True, 1), _c("Pavel Novak", "Technical evaluator", True, 2)],
        [_s(k, 1, "Discovery call", 18, "Ines Duarte", "buyer", "We are also looking at Parallax. Their price is lower, but their reporting is rigid."),
         _s(k, 2, "Technical review", 8, "Pavel Novak", "buyer", "Your import API handled our messy carrier files better than the other tool we tried."),
         _s(k, 3, "Technical review", 8, "Jordan Ellis", "seller", "We can run a pilot on one region first and compare against Parallax on the same files.")],
        industry="Logistics", tags=["competitive", "pilot"]))

    k = "D-104"
    d.append(Deal(k, "Northgate Freight", 268, "Proposal", 14, None,
        [_c("Priya Raman", "Economic buyer", False, 41), _c("Colm Hendry", "Champion", True, 16), _c("Sana Aziz", "Technical evaluator", True, 11)],
        [_s(k, 1, "Discovery call", 33, "Colm Hendry", "buyer", "The dispatch team wants this, but the cost is the question. Finance will push back on the price."),
         _s(k, 2, "Proposal walkthrough", 16, "Colm Hendry", "buyer", "I will take the proposal to the leadership meeting. I cannot promise a date."),
         _s(k, 3, "Technical review", 11, "Sana Aziz", "buyer", "The integration looks fine. We would need the rollout to land before the quarter ends."),
         _s(k, 4, "Proposal walkthrough", 16, "Jordan Ellis", "seller", "Happy to join that meeting if it helps. Let me know the date.")],
        industry="Freight", tags=["at-risk", "single-threaded"]))

    k = "D-105"
    d.append(Deal(k, "Meridian Foods", 98, "Proposal", 21, "Redlines back from their counsel",
        [_c("Lucas Pereira", "Champion", True, 2), _c("Hana Sato", "Economic buyer", True, 5), _c("Brigid Moore", "Legal", True, 1)],
        [_s(k, 1, "Proposal walkthrough", 12, "Hana Sato", "buyer", "Budget is approved. We are ready to move once legal signs off on the data terms."),
         _s(k, 2, "Legal call", 4, "Brigid Moore", "buyer", "Two clauses on data retention need changes. I expect redlines by Tuesday."),
         _s(k, 3, "Legal call", 4, "Jordan Ellis", "seller", "We can accept the retention change. I will hold the stage until your counsel confirms.")],
        locked_reason="Contract is in legal review; the stage is frozen until redlines are agreed.", industry="Food manufacturing", tags=["legal"]))

    k = "D-106"
    d.append(Deal(k, "Kestrel Robotics", 54, "Discovery", 70, "Book the technical deep dive",
        [_c("Wen Zhao", "Champion", True, 1), _c("Rafael Imani", "Economic buyer", True, 4)],
        [_s(k, 1, "Discovery call", 5, "Wen Zhao", "buyer", "Our forecasts miss by double digits every quarter, and the board is asking why."),
         _s(k, 2, "Discovery call", 5, "Rafael Imani", "buyer", "I am excited about a pilot if we can show a first result before the board meeting in January.")],
        industry="Manufacturing", tags=["early"]))

    k = "D-107"
    d.append(Deal(k, "Alder & Finch Insurance", 320, "Negotiation", 10, "Final pricing call on Dec 21",
        [_c("Odessa Quinn", "Economic buyer", True, 2), _c("Marcus Bell", "Champion", True, 1), _c("Yuki Tan", "Legal", True, 3)],
        [_s(k, 1, "Pricing call", 7, "Odessa Quinn", "buyer", "Quillbase came in 15 percent lower. I need a reason to stay with you on price."),
         _s(k, 2, "Pricing call", 7, "Marcus Bell", "buyer", "The team has signed off on your workflow. Our deadline is the end of the quarter."),
         _s(k, 3, "Pricing call", 7, "Jordan Ellis", "seller", "I will bring a three-year total cost comparison to the call on the 21st.")],
        industry="Insurance", tags=["competitive", "price"]))

    k = "D-108"
    d.append(Deal(k, "Oakline Health Network", 175, "Evaluation", 45, None,
        [_c("Dr. Imelda Cruz", "Champion", True, 8), _c("Frank Osei", "Technical evaluator", True, 12)],
        [_s(k, 1, "Technical review", 12, "Frank Osei", "buyer", "Before we go further we need your SOC 2 report and a completed security questionnaire."),
         _s(k, 2, "Technical review", 12, "Dr. Imelda Cruz", "buyer", "Clinicians like the demo. I do not yet know who signs the budget for this."),
         _s(k, 3, "Technical review", 12, "Jordan Ellis", "seller", "I will send the SOC 2 report today.")],
        industry="Healthcare", tags=["security-review", "no-buyer"]))

    k = "D-109"
    d.append(Deal(k, "Tidewell Energy", 72, "Discovery", 80, "Intro call with their operations lead",
        [_c("Gus Halvorsen", "Technical evaluator", True, 3)],
        [_s(k, 1, "Discovery call", 3, "Gus Halvorsen", "buyer", "I am evaluating tools for the operations team. I am not sure the budget exists this year."),
         _s(k, 2, "Discovery call", 3, "Jordan Ellis", "seller", "Who else on your team should join the next conversation?")],
        industry="Energy", tags=["early", "no-champion"]))

    k = "D-110"
    d.append(Deal(k, "Pinecrest Software", 41, "Proposal", 18, "Countersign the order form",
        [_c("Noor Haddad", "Champion", True, 1), _c("Elias Wren", "Economic buyer", True, 2)],
        [_s(k, 1, "Proposal walkthrough", 4, "Elias Wren", "buyer", "Budget is approved and I have signed off on the order form. Send it over for countersignature."),
         _s(k, 2, "Proposal walkthrough", 4, "Noor Haddad", "buyer", "The team is excited after the pilot. We want to go live before the January release.")],
        industry="Software", tags=["close-ready"]))
    return d


DEALS: list[Deal] = _deals()
DEAL_BY_ID = {x.id: x for x in DEALS}


@dataclass
class Persona:
    id: str
    name: str
    title: str
    company: str
    difficulty: str
    goal: str
    opener: str
    objections: list[str]
    facts: list[str]
    reactions: dict[str, list[str]]
    suggestions: list[str] = field(default_factory=list)


PERSONAS: list[Persona] = [
    Persona(
        "cfo", "Priya Raman", "CFO", "Northgate Freight", "Hard",
        "Find out whether the payback is real before she will sponsor a meeting with her team.",
        "I have ten minutes. Our dispatch team likes your product, but I have not seen a number that tells me it pays for itself.",
        ["Your price is higher than the tool we use today, and I have to defend every line item.",
         "A migration like this ties up my team for a quarter. What happens to my month-end close?",
         "Two vendors have promised me forty percent savings this year. I have not seen one deliver."],
        ["Detention fees run about 1.8 million dollars a year across our lanes.", "Month-end close takes nine working days today.", "The dispatch team is 34 people across two depots."],
        {
            "discovery": ["Fair question to ask.", "Good, you are asking rather than pitching.", "Let me answer that directly."],
            "ack": ["Thank you for hearing that.", "That is a reasonable way to put it."],
            "evidence": ["That is the first concrete number I have heard today.", "A named customer and a figure helps. I will check it."],
            "pushy": ["Please do not tell me what I need to do.", "That sounds like a pitch. I am less interested now."],
            "none": ["I am not sure that answers my question.", "Go on, but be specific."],
            "ramble": ["You have said a lot. What is the one point I should keep?"],
            "next_ok": ["Thirty minutes with my controller on Thursday works. Send an agenda."],
            "next_early": ["It is too early for me to commit anyone's time."],
        },
        suggestions=[
                "What does a late shipment cost you today?",
                "I hear you on price. How are you measuring payback now?",
                "That makes sense. A similar customer saved 27 percent in a 6-week pilot.",
                "Who else needs to see the numbers, and how do they decide?",
                "Fair concern about the migration. A pilot on one depot keeps close unchanged for 8 weeks.",
                "Can we schedule thirty minutes with your controller on Thursday?",
            ],
    ),
    Persona(
        "ciso", "Dale Foster", "Head of IT Security", "Brightwater Utilities", "Medium",
        "Decide whether the vendor's security answers are specific enough to pass review.",
        "Before we talk features: where does our data live, and who at your company can read it?",
        ["Your SOC 2 report is eight months old. What changed since then?",
         "We are regulated. I cannot approve anything that sends records to a model provider."],
        ["We keep customer records for seven years.", "Our last audit finding was an unmanaged service account.", "The review board meets on the first Tuesday of each month."],
        {
            "discovery": ["Good question. Here is where we are.", "That is the right thing to ask."],
            "ack": ["Appreciated.", "Understood. That is how I read it as well."],
            "evidence": ["A named control and a date is what I need.", "That is specific enough to write down."],
            "pushy": ["Please do not rush a security review.", "Pressure does not help me approve this."],
            "none": ["That does not tell me anything I can put in the review.", "I need something concrete."],
            "ramble": ["Short answers please. I have a checklist."],
            "next_ok": ["Send the report and book thirty minutes with my team on Wednesday."],
            "next_early": ["I cannot book a review before I have the report."],
        },
        suggestions=[
                "What does your review board need from us first?",
                "That is a fair point. Which control would you want evidence for, and how recent should it be?",
                "I understand. Our SOC 2 Type II report covers 12 months and was completed in October.",
                "How does your board decide when a vendor is ready for the next step?",
                "Fair concern on model providers. For example, customer records stay in your region and are never sent to a provider.",
                "Can I send the report today and book thirty minutes with your team on Wednesday?",
            ],
    ),
    Persona(
        "champ", "Colm Hendry", "Dispatch Operations Manager", "Northgate Freight", "Easy",
        "Help a friendly champion who has gone quiet get the deal in front of leadership.",
        "Sorry I have been slow to reply. Things have been hectic and I have not found the right moment to bring this up.",
        ["I am not sure how to explain the cost to finance without a clear story."],
        ["The leadership meeting is on January 8.", "The CFO cares most about detention fees.", "I have never presented to the leadership group before."],
        {
            "discovery": ["Glad you asked. That helps me think.", "Good question, here is what I know."],
            "ack": ["Thanks for understanding.", "That makes me feel better about it."],
            "evidence": ["That is exactly the kind of example I can repeat to finance.", "I can use that number in the meeting."],
            "pushy": ["I do not want to be pushed on this.", "That makes it harder for me to bring it up."],
            "none": ["Hm. I am not sure how to use that.", "Can you say that another way?"],
            "ramble": ["I lost the thread. Can you give me the short version?"],
            "next_ok": ["Yes. Let's draft one page together on Monday."],
            "next_early": ["Not yet. I need to think about what to say first."],
        },
        suggestions=[
                "No problem at all, I understand. What would help you most to bring this to your leadership meeting?",
                "How do you think the CFO will react to the cost?",
                "That makes sense. A similar customer showed finance a 30 percent drop in detention fees from a 6-week pilot.",
                "Who else would you want in the room on January 8?",
                "I hear you. For example, one page with the 2 numbers finance cares about is usually enough.",
                "Can we set up a working session on Monday to draft it?",
            ],
    ),
]
PERSONA_BY_ID = {p.id: p for p in PERSONAS}

ASSET_TYPES = ["Battlecard", "One-pager", "Case study", "Deck", "Email template", "Playbook"]
PRODUCTS = ["Tallyflow Core", "Tallyflow Forecasting", "Tallyflow Renewals"]
THEMES = [
    "payback", "security review", "migration", "pricing objection", "executive summary", "champion enablement",
    "competitive switch", "renewal", "pilot plan", "implementation", "integration", "board report",
    "discovery questions", "multi-site rollout", "procurement", "data retention", "reporting", "onboarding",
]
INDUSTRIES = ["Freight", "Insurance", "Healthcare", "Utilities", "Manufacturing", "Software", "Food", "Energy", "Retail", "Education"]
OWNERS = ["Ravi Kapoor", "Elena Voss", "Tomas Reyes", "Aisha Bello", "Greta Lund", "Samir Haddad", "Ola Nystrom", "Beck Tran"]


def _library() -> list[dict]:
    rnd = random.Random(2026)
    out = []
    for i in range(3000):
        t = rnd.choice(ASSET_TYPES)
        p = rnd.choice(PRODUCTS)
        theme = rnd.choice(THEMES)
        ind = rnd.choice(INDUSTRIES)
        age = rnd.randint(2, 520)
        status = "Needs review" if age > 365 else ("Draft" if rnd.random() < 0.12 else "Approved")
        pct = rnd.choice([12, 18, 22, 27, 31, 35, 41])
        weeks = rnd.choice([3, 4, 6, 8, 10])
        out.append({
            "id": f"A-{i + 1:04d}",
            "title": f"{ind}: {theme} {t.lower()}" if t != "Email template" else f"{ind}: {theme} email",
            "type": t, "product": p, "industry": ind, "theme": theme,
            "status": status, "updated_days": age, "owner": rnd.choice(OWNERS),
            "facts": [
                f"Customers in {ind.lower()} cut {theme} effort by {pct} percent in a {weeks}-week pilot.",
                f"{p} connects to the systems a {ind.lower()} team already uses, with no change to their data model.",
                f"A named owner and a {weeks}-week plan are included for the {theme} workstream.",
            ],
        })
    return out


LIBRARY: list[dict] = _library()
LIBRARY_BY_ID = {a["id"]: a for a in LIBRARY}

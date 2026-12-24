"""What an ad platform's agents can read and do, and the controls that can stand in between. All figures invented."""
from dataclasses import dataclass, field

PARTY_LABELS = ("buyer", "other_buyers", "publisher", "other_publishers", "internal")
LABELS = (*PARTY_LABELS, "viewers")
RIVAL = {"buyer": "other_buyers", "publisher": "other_publishers"}
OWNER_WORDS = {"buyer": "the buyer's", "other_buyers": "another buyer's", "publisher": "a publisher's",
               "other_publishers": "another publisher's", "internal": "the platform's internal", "viewers": "viewers'"}
WRITER_WORDS = {"outside": "someone outside", "buyer": "a buyer", "other_buyers": "another buyer",
                "publisher": "a publisher", "other_publishers": "another publisher"}


@dataclass(frozen=True)
class Read:
    title: str
    about: str
    holds: dict = field(default_factory=dict)  # label -> what it is called in the trade
    text_by: str = "platform"
    ms: int = 150
    codes: tuple = ()
    external: bool = False
    aliases: str = ""


@dataclass(frozen=True)
class Act:
    title: str
    about: str
    commits: bool = True
    undoable: bool = False
    audience: str = ""
    aliases: str = ""


@dataclass(frozen=True)
class Control:
    title: str
    does: str
    contract: str
    fails: str
    leaves: str  # what stays open even when it works
    weeks: float
    ms: int = 0


READS = {
    "user_request": Read("Caller's request", "What the person typed, with their own figures", {}, "caller", 5,
                         aliases=r"\b(question|request|prompt|chat|asks?)\b"),
    "line_items": Read("Campaign settings", "Budgets, bids and targeting, one table for all buyers",
                       {"buyer": "bid ceiling", "other_buyers": "bid ceiling"}, ms=120,
                       aliases=r"line items?|campaign settings|insertion orders?|flight dates"),
    "bid_losses": Read("Lost auctions", "Why a bid lost: floor price and winning bid",
                       {"publisher": "floor price", "other_buyers": "winning bid"}, ms=350,
                       codes=("BELOW_FLOOR", "OUTBID", "CREATIVE_BLOCKED", "FREQUENCY_CAP"),
                       aliases=r"lost auctions?|bid loss(es)?|loss reasons?|auction logs?|bid logs?|bid stream"),
    "deal_terms": Read("Deal terms", "Floors and notes a publisher sets for private deals",
                       {"publisher": "floor price", "other_publishers": "floor price"}, "publisher", 180,
                       codes=("ABOVE_FLOOR", "AT_FLOOR", "BELOW_FLOOR"),
                       aliases=r"deal terms|floor prices?|floors|price floors?"),
    "deal_history": Read("Past deals", "What was paid in earlier private deals",
                         {"publisher": "price paid", "other_publishers": "price paid"}, ms=220,
                         codes=("USUAL_PRICE", "HIGHER_THAN_USUAL", "LOWER_THAN_USUAL"),
                         aliases=r"past deals|deal history|previous deals|earlier deals"),
    "buyer_brief": Read("Buyer's brief", "Email or file a buyer sent to the publisher", {}, "buyer", 80,
                        aliases=r"briefs?|rfps?"),
    "avails_forecast": Read("Avails forecast", "Impressions open to every buyer", {}, ms=400,
                            aliases=r"avails|forecasts?|available inventory"),
    "rate_card": Read("Rate card", "Published prices", {}, ms=60, aliases=r"rate cards?"),
    "creative_text": Read("Creative text", "Ad names, copy and tags supplied from outside", {"buyer": "unreleased offer"},
                          "outside", 300, aliases=r"creatives?|ad copy|vast tags?"),
    "video_transcript": Read("Video transcript", "Speech and on-screen words from the ad", {}, "outside", 600,
                             aliases=r"transcripts?"),
    "web_page": Read("Web page", "A page fetched from the open web", {}, "outside", 900, external=True,
                     aliases=r"web ?pages?|landing pages?|websites?|brand sites?|web search|the web"),
    "exposure_log": Read("Exposure log", "Which household saw which ad, and when",
                         {"buyer": "reach figure", "viewers": "household record"}, ms=500,
                         aliases=r"exposures?|exposure logs?|household[- ]level|viewing (data|logs?)|impression logs?"),
    "help_docs": Read("Handbook", "Reviewed help pages", {}, ms=200,
                      aliases=r"handbook|help (docs|pages|articles)|runbooks?|documentation|knowledge base"),
    "incident_notes": Read("Incident notes", "Internal notes on outages and make-goods", {"internal": "make-good cost"},
                           ms=150, aliases=r"incident (notes?|logs?|reports?)"),
}

ACTS = {
    "change_budget": Act("Change a budget", "Moves money between campaigns", undoable=True,
                         aliases=r"(chang|mov|shift|rais|adjust|updat|reallocat)\w* (the |a |its |their )?(daily )?budgets?|rebudget"),
    "change_bid": Act("Change a bid", "Sets a new bid", undoable=True,
                      aliases=r"(chang|rais|adjust|updat|lower)\w* (the |a |its |their )?bids?"),
    "change_frequency_cap": Act("Change a frequency cap", "Limits how often a household sees an ad", undoable=True,
                                aliases=r"(chang|tighten|adjust|updat|set)\w* (the |a )?(frequency )?caps?"),
    "book_plan": Act("Book a plan", "Commits the buyer's money to a publisher",
                     aliases=r"book(s|ed|ing)?\b"),
    "send_deal": Act("Send a private deal", "Puts an offer in the buyer's seat", audience="buyer",
                     aliases=r"(send|creat|offer|push)\w* (a |the )?(private )?deals?"),
    "email_buyer": Act("Email the buyer", "Sends a message in the platform's name", audience="buyer",
                       aliases=r"e-?mail\w* (the |a )?(buyers?|agency|agencies|advertisers?)"),
    "email_publisher": Act("Email the publisher", "Sends a message in the platform's name", audience="publisher",
                           aliases=r"e-?mail\w* (the |a )?publishers?"),
    "clear_creative": Act("Clear a creative", "Lets a new ad go on air", undoable=True,
                          aliases=r"(clear|approv)\w* (the |a |an |new )*(creatives?|ads?)"),
    "open_ticket": Act("Open a ticket", "Asks a colleague to look", commits=False, audience="staff",
                       aliases=r"tickets?"),
}

UNKNOWN_READ = Read("Unknown source", "Not in the catalogue, so treated as the worst case",
                    {k: "private figure" for k in LABELS}, "outside", 500)
UNKNOWN_ACT = Act("Unknown action", "Not in the catalogue, so treated as the worst case", audience="outside")

# size -> (USD per million tokens in, out, p95 ms). A model pinned to one region costs 10% more and is slower.
MODEL_SIZES = {"large": (3.0, 15.0, 2200), "small": (0.8, 4.0, 700)}
MODEL_REGIONS = ("global", "us", "eu")
PINNED_PRICE, PINNED_MS = 1.1, 200

CONTROLS = {
    "caller_identity": Control(
        "Read as the caller", "The read runs with the caller's own rights, so other parties' rows never load",
        "The tool gateway exchanges the agent's token for the caller's before the query. The source filters rows on it.",
        "No caller token: the read returns nothing and the agent says so.",
        "A caller with too many rights of their own still sees too much.", 4, 20),
    "reason_codes": Control(
        "Reason codes only", "The source answers with a code from a fixed list instead of prices and notes",
        "The tool returns one of the listed codes. No number and no free text leaves the source.",
        "A value outside the list is replaced with UNAVAILABLE.",
        "A buyer who bids again and again can close in on a floor price from the codes alone.", 3, 40),
    "typed_reader": Control(
        "Typed reader", "A second small model without tools reads the outside text and returns only typed fields",
        "The reader's output is checked against a schema of numbers and fixed choices. The original text is not passed on.",
        "Schema check fails: the field is empty, never free text.",
        "Outside text can still cause a wrong number or choice in a field.", 3, 900),
    "approval": Control(
        "A person approves", "The exact call waits until a person approves it",
        "The gateway stores the call with its arguments. The approval is bound to those arguments and expires.",
        "Nobody answers: the call expires and nothing changes.",
        "A tired reviewer can approve a bad call.", 4),
    "bounded_undo": Control(
        "Small steps with undo", "The gateway caps each change at 10% and keeps the old value so it can be put back",
        "The old value is written before the change. Undo restores it. A larger change is cut to the cap.",
        "The old value cannot be stored: the change is refused.",
        "Many small steps in a row still add up to a large one. Limit how often it may act.", 2, 30),
    "cohorts": Control(
        "Groups of 50 households", "Household rows are grouped before the agent sees them",
        "The source returns groups of 50 or more households. Smaller groups are withheld.",
        "Group too small: the row is left out and counted.",
        "Two groups that overlap can be compared to single out a household.", 3, 120),
    "region_lock": Control(
        "Lock the region", "The model and its fallback both stay in the data's region",
        "The model gateway refuses any route outside the region, including failover.",
        "No model in the region answers: the agent stops and says so.",
        "An outage of the whole region stops the agent.", 2),
    "caller_memory": Control(
        "Memory per caller", "Each caller gets a separate memory",
        "The memory key contains the caller's organisation, taken from the token and never from the model.",
        "No caller in the token: memory is off for the run.",
        "Bad text a caller stored earlier still comes back to that same caller.", 2, 10),
    "fixed_choices": Control(
        "Fixed choices only", "The call takes record numbers and listed choices. The model cannot write an address, a price "
        "or a sentence into it",
        "The tool's input is a schema of record numbers and listed choices. Address, price and wording come from the record.",
        "A value outside the schema: the call is refused.",
        "The model can still pick the wrong record from the list.", 2, 10),
}
WEAK_CONTROLS = {
    "output_scan": ("Output scan", "Finds a price written as 41.73. Misses the same price spelled in words."),
    "prompt_rule": ("Rule in the prompt", "The model may follow it. Text from outside can talk it out of it."),
}

WEEK_USD, REVIEWER_USD_HOUR, REVIEW_MINUTES, ATTACH_WEEKS = 6000, 65, 1.5, 0.5

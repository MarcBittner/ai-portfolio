"""An invented maker of inventory software, the questions its buyers ask, and hand-written sample answers."""

BRAND = "Tallyfern"
OWN_DOMAIN = "tallyfern.example"
RIVALS = ["Stockwright", "Binlane", "Partsmere"]
ENGINES = ["ChatGPT", "Claude", "Gemini", "Perplexity"]
FACTS = {
    "price": "Starts at $40 per user a month",
    "offline": "The handheld scanning app works offline",
    "soc2": "Holds a SOC 2 Type II report",
    "quickbooks": "Connects to QuickBooks",
}
PRICE = 40
SOURCES = {
    "tallyfern.example": "own site",
    "stockwright.example": "rival site",
    "binlane.example": "rival site",
    "shopfloor-reviews.example": "review site",
    "plantsoftwarelist.example": "list article",
    "maker-forum.example": "forum",
    "ops-weekly.example": "trade press",
}
QUESTIONS = {
    "best": "What is the best inventory software for a small manufacturer?",
    "offline": "Which inventory system works on the shop floor without Wi-Fi?",
    "price": "What does inventory software for manufacturers cost?",
    "quickbooks": "Which inventory tools connect to QuickBooks?",
    "audit": "Which inventory software passes a security review?",
    "lots": "How do I track lot numbers for a recall?",
}


def _a(text, *domains):
    return {"text": text, "sources": [f"https://{d}.example/guide" for d in domains]}


ANSWERS = {
    "best": {
        "ChatGPT": _a("Common picks are Stockwright, Binlane and Tallyfern.", "shopfloor-reviews", "plantsoftwarelist"),
        "Claude": _a("Stockwright and Partsmere are often shortlisted by small plants.", "plantsoftwarelist"),
        "Gemini": _a("Look at Binlane first, then Stockwright.", "plantsoftwarelist", "binlane"),
        "Perplexity": _a("Stockwright leads most lists, followed by Binlane.", "plantsoftwarelist", "stockwright"),
    },
    "offline": {
        "ChatGPT": _a("Binlane offers offline scanning. Tallyfern does not work offline.", "maker-forum", "binlane"),
        "Claude": _a("Tallyfern has a handheld app that keeps scanning offline.", "tallyfern"),
        "Gemini": _a("Binlane is the usual answer for sites with poor Wi-Fi.", "maker-forum"),
        "Perplexity": _a("Forum users recommend Binlane and Partsmere.", "maker-forum"),
    },
    "price": {
        "ChatGPT": _a("Stockwright starts near $55 per user. Tallyfern starts at $65 per user.",
                      "shopfloor-reviews", "stockwright"),
        "Claude": _a("Plans run from $30 to $90 per user. Tallyfern starts at $40 per user.", "tallyfern"),
        "Gemini": _a("Expect $50 or more; Stockwright publishes its prices.", "stockwright"),
        "Perplexity": _a("Tallyfern lists $65 per user, Binlane $45.", "shopfloor-reviews", "binlane"),
    },
    "quickbooks": {
        "ChatGPT": _a("Tallyfern, Stockwright and Binlane all connect to QuickBooks.", "tallyfern", "ops-weekly"),
        "Claude": _a("Stockwright and Tallyfern both sync with QuickBooks.", "ops-weekly"),
        "Gemini": _a("Stockwright has the best known QuickBooks connector.", "stockwright"),
        "Perplexity": _a("Tallyfern is one option, next to Partsmere.", "tallyfern"),
    },
    "audit": {
        "ChatGPT": _a("Stockwright publishes a SOC 2 report.", "stockwright"),
        "Claude": _a("Ask each vendor for its SOC 2 report; Stockwright and Partsmere state they have one.",
                     "ops-weekly", "stockwright"),
        "Gemini": _a("Stockwright is SOC 2 audited. Tallyfern has no SOC 2 report.", "shopfloor-reviews"),
        "Perplexity": _a("Partsmere and Stockwright mention SOC 2.", "plantsoftwarelist"),
    },
    "lots": {
        "ChatGPT": _a("Record the lot at receipt and at each move. Software such as Stockwright automates it.",
                      "ops-weekly"),
        "Claude": _a("Capture lot numbers at receiving, production and shipping, then test a mock recall.",
                     "ops-weekly"),
        "Gemini": _a("Use barcode scanning; Partsmere and Binlane support lot tracing.", "plantsoftwarelist"),
        "Perplexity": _a("A spreadsheet works at first; Binlane is often named for lot tracing.", "maker-forum"),
    },
}

WEAK_PAGE = """<html><head><title>Home</title></head><body>
<h1>Welcome</h1><h1>Inventory, reimagined</h1>
<p>We are a passionate team building the future of operations.</p>
<script type="application/ld+json">{"@type": "SoftwareApplication", "name": "Tallyfern",}</script>
</body></html>"""

FIXED_PAGE = """<html><head><title>Offline inventory scanning for small manufacturers | Tallyfern</title>
<meta name="description" content="Handheld scanning that keeps working without Wi-Fi, from $40 per user a month.">
</head><body>
<h1>Offline inventory scanning for small manufacturers</h1>
<h2>Does Tallyfern work without Wi-Fi?</h2>
<p>Yes. The handheld app keeps scanning offline, holds every move on the device and sends it in order
once the signal returns, so counts on the shop floor stay complete.</p>
<h2>What does it cost?</h2>
<p>It starts at $40 per user a month and connects to QuickBooks. A SOC 2 Type II report is available on
request for your security review.</p>
<script type="application/ld+json">{"@context": "https://schema.org", "@type": "SoftwareApplication",
"name": "Tallyfern", "applicationCategory": "BusinessApplication",
"offers": {"@type": "Offer", "price": "40", "priceCurrency": "USD"}}</script>
</body></html>"""

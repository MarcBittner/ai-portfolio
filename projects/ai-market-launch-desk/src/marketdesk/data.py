"""Every lab, model, benchmark, handle and number here is invented."""

# (id, kind, question, mentions_7d, mentions_prev_7d, days_left, public_source, listed, where)
TOPICS = [
    ("open-code", "benchmark", "Will an open-weight model take the top score on the Harbor Code benchmark before April 1?", 4200, 1900, 92, "Harbor Code public leaderboard", False, "local-model forum"),
    ("aster-5", "release", "Will Aster Labs release Aster 5 before March 1?", 6100, 4800, 61, "Aster Labs release notes page", False, "AI social"),
    ("cinder-weights", "release", "Will Cinder AI publish downloadable weights for Ember 3 this quarter?", 2600, 700, 90, "Cinder AI model repository", False, "local-model forum"),
    ("math-olymp", "benchmark", "Will any model score 90% or higher on the Ridge Math set before July 1?", 1800, 1500, 183, "Ridge Math results page", False, "research newsletters"),
    ("borealis-ceo", "news", "Will Borealis Lab name a new chief executive before June 30?", 900, 2100, 182, "Borealis Lab press page", False, "AI social"),
    ("agi-claim", "timeline", "Will a major lab say it has reached AGI this year?", 5200, 5000, 365, "", False, "AI forum"),
    ("aster-price", "news", "Will Aster Labs cut its flagship API price before May 1?", 1300, 400, 121, "Aster Labs pricing page", False, "developer newsletters"),
    ("video-60", "release", "Will any lab offer 60-second video generation to the public before May 1?", 2100, 1400, 121, "Product page of the lab", False, "AI video creators"),
    ("borealis-3", "release", "Will Borealis 3 be released before February 15?", 3900, 3600, 47, "Borealis Lab release notes page", True, "AI social"),
    ("agent-bench", "benchmark", "Will an agent complete half the Longhaul tasks unaided before September 1?", 700, 250, 244, "Longhaul public results table", False, "research newsletters"),
]

# What a rulebook for each kind must decide, and the awkward cases that test it.
CHOICES = {
    "counts": ("What counts", {"public": "Anyone can use or download it", "preview": "A limited preview or waitlist is enough", "announce": "An official announcement is enough"}),
    "tie": ("A tie for first", {"yes": "Counts as YES", "no": "Counts as NO"}),
    "rescore": ("Scores changed after the cutoff", {"frozen": "Ignored: the record at the cutoff decides", "latest": "Followed: the latest record decides"}),
    "offline": ("Source of record goes offline", {"archive": "Use the last archived copy before the cutoff", "no": "Resolve NO", "committee": "A named panel decides within 7 days"}),
}
FIELDS = {"release": ["counts", "offline"], "benchmark": ["tie", "rescore", "offline"], "news": ["counts", "offline"], "timeline": ["counts", "offline"]}

CASES = {
    "counts": [
        ("Announced on stage, nothing to try before the cutoff", {"public": "NO", "preview": "NO", "announce": "YES"}),
        ("Waitlist preview opens the day before the cutoff", {"public": "NO", "preview": "YES", "announce": "YES"}),
    ],
    "tie": [("The new model ties the current leader to the decimal", {"yes": "YES", "no": "NO"})],
    "rescore": [("The leader is disqualified a week after the cutoff", {"frozen": "YES", "latest": "NO"})],
    "offline": [("The source page is down on the cutoff day; yesterday's copy shows it happened", {"archive": "YES", "no": "NO", "committee": "PANEL"})],
}

# (id, name, kind, cost in dollars, expected new traders). Invented rate card.
CHANNELS = [
    ("thread", "Founder thread on AI social", "organic", 0, 40),
    ("forum", "Post in the local-model forum", "organic", 0, 30),
    ("letter", "Sponsor slot, AI newsletter", "paid", 900, 75),
    ("creator", "Affiliate: AI video creator", "affiliate", 1500, 160),
    ("xads", "Paid social, static card", "paid", 600, 30),
    ("video", "Paid social, 15-second video", "paid", 2000, 95),
    ("reddit", "Paid forum promotion", "paid", 400, 24),
]

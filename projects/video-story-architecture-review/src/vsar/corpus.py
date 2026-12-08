"""Synthetic review bundle for an invented youth-sports video platform. Every party, place and figure is made up.

A document is {id, file, title, date, pages}; a page is {"text": ...} or a scanned grid from
``ocr.make_scan``. ``KEY`` is the labelled answer key the eval scores against (value None = the
bundle does not state the term).
"""

from vsar.ocr import make_scan

ROADMAP = [
    """PLAYREEL PLATFORM ROADMAP AND PILOT PLAN

PlayReel turns raw tripod-camera footage of youth games into short athlete story videos. This plan covers the pilot phase.

1. Pilots. We are validating the product with 2 pilot customers before software development starts.

2. Volume. Each pilot is expected to produce 400 stories per month.

3. Story Shape. A finished story runs 90 seconds, with about 1,100 characters of narration and 300 analysed frames for athlete recognition.""",
    """4. Phases. Phase 1 is the package-sales MVP and takes 10 weeks. Phase 2 is the video capture network. Phase 3 is athlete recognition. Phase 4 is story creation.

5. Budget. The build budget is $180,000 for all four phases.

6. Active Users. Parents and coaches are expected to reach 1,500 monthly active users across both pilots.""",
]

PRICING = [
    """VENDOR PRICING SHEET (collected from public pricing pages)

1. RenderBox Video API. RenderBox charges $0.40 per rendered minute. Typical render time is 45 seconds for one minute of video.

2. VoiceForge Speech API. VoiceForge charges $0.18 per 1,000 characters of narration.""",
    """3. VisionSpot Recognition API. VisionSpot charges $1.20 per 1,000 frames analysed. VisionSpot states jersey-number accuracy of 91 percent on its own test set.

4. GateKeep Sign-in. GateKeep charges $0.02 per monthly active user.

5. Custom Voice. No price is listed for custom voice cloning.""",
]

PRIVACY = [
    """PRIVACY AND DATA HANDLING NOTES (draft)

Athletes are between 8 and 17 years old. Footage, names and jersey numbers are personal data about children.

1. Consent. Parental consent is collected by a checkbox the parent ticks on the signup page.

2. Retention. Raw video is kept until the customer cancels.

3. Isolation. Each pilot customer's data is stored in a separate database schema.""",
    """4. Rosters. Team rosters are imported from school districts as spreadsheets.

5. Vendors. Data processing agreements are signed with none of the vendors yet. Raw clips are sent to the recognition and voice vendors.

6. Access. Coaches and parents sign in with email and password.""",
]

PROPOSAL = [
    """DEVELOPMENT PROPOSAL

Northgate Studio proposes to build the PlayReel platform for a fixed price.

1. Price. The fixed price for all four phases is $214,000.

2. Timeline. Delivery takes 26 weeks from the start date.

3. Milestones. Work is split into 5 milestones.

4. Payment. 40 percent of the price is due before work starts.""",
    """5. Intellectual Property. Intellectual property in the deliverables transfers to Client upon final payment.

6. Acceptance. Client has 5 business days to review each milestone. Silence is deemed acceptance.

7. Warranty. Northgate Studio fixes defects reported within 30 days after final delivery.

8. Staffing. Northgate Studio may use subcontractors without notice.""",
    """Optional custom modules. A custom render pipeline costs $38,000 to build plus $900 per month hosting. A custom recognition model costs $62,000 to build plus $1,400 per month GPU hosting.

Signed for Northgate Studio.""",
]

CHANGE_ORDER = """CHANGE ORDER 1

This Change Order amends the Development Proposal after the scope review.

A. Delivery now takes 30 weeks from the start date.

B. The fixed price is now $2?0,000 for all four phases.

C. Everything else in the Proposal is unchanged."""

EDGE = [
    """EDGE DEVICE AND NETWORK SPEC (integrator draft)

1. Cameras. Each venue has 12 tripod cameras.

2. Encoding. Each camera streams at 6 Mbps.

3. Uplink. The venue internet uplink is 50 Mbps.

4. Ingestion. Clips upload to object storage over HTTPS in 8 MB parts."""
]

CLIP_TEST = """PILOT CLIP TEST NOTES

We ran the VisionSpot trial on 40 pilot clips from a youth soccer game.

Jersey numbers were read correctly in 31 of 40 clips.

Low light and motion blur caused most of the misses."""

EMAIL = """From: founder@playreel.example
Subject: parent note and vendor call

A parent (maria.lopez@example.com, phone (555) 013-4477) asked about her son, born 04/12/2013, appearing in the videos. On the vendor call the RenderBox rep floated $0.25 per rendered minute if we commit, but use the price sheet until that is in writing."""


def _p(t: str) -> dict:
    return {"text": t}


def bundle_demo() -> list[dict]:
    return [
        {"id": "D1", "file": "01_roadmap.pdf", "title": "Platform Roadmap and Pilot Plan", "date": "2026-10-01",
         "pages": [_p(t) for t in ROADMAP]},
        {"id": "D2", "file": "02_vendor_pricing.pdf", "title": "Vendor Pricing Sheet", "date": "2026-10-10",
         "pages": [_p(t) for t in PRICING]},
        {"id": "D3", "file": "03_privacy_notes.pdf", "title": "Privacy and Data Handling Notes", "date": "2026-10-14",
         "pages": [_p(t) for t in PRIVACY]},
        {"id": "D4", "file": "04_agency_proposal.pdf", "title": "Offshore Agency Development Proposal",
         "date": "2026-10-20", "pages": [_p(t) for t in PROPOSAL]},
        {"id": "D5", "file": "05_change_order_SCAN.pdf", "title": "Change Order 1 to Proposal", "date": "2026-11-02",
         "pages": [make_scan(CHANGE_ORDER, 1)]},
        {"id": "D6", "file": "06_edge_network_spec.pdf", "title": "Edge Device and Network Spec", "date": "2026-10-25",
         "pages": [_p(t) for t in EDGE]},
        {"id": "D7", "file": "07_clip_test_SCAN.pdf", "title": "Pilot Clip Test Notes", "date": "2026-11-05",
         "pages": [make_scan(CLIP_TEST, 3)]},
        {"id": "D8", "file": "08_founder_email.eml", "title": "Email: parent note and vendor call",
         "date": "2026-11-06", "pages": [_p(EMAIL)]},
    ]


def bundle_other() -> list[dict]:
    return [{"id": "X1", "file": "x1_roadmap.pdf", "title": "Platform Roadmap and Pilot Plan", "date": "2026-01-01",
             "pages": [_p("ROADMAP\n\nProject Nightjar. We are validating the product with 9 pilot customers.")]}]


BUNDLES = {"demo-platform": bundle_demo, "other-platform": bundle_other}
DEFAULT_TENANT = "demo-platform"

KEY = {
    "pilot_customers": {"value": "2 pilots", "doc": "D1", "page": 1},
    "stories_per_month": {"value": "400 stories/month per pilot", "doc": "D1", "page": 1},
    "story_seconds": {"value": "90 seconds", "doc": "D1", "page": 1},
    "narration_chars": {"value": "1,100 characters", "doc": "D1", "page": 1},
    "frames_per_story": {"value": "300 frames", "doc": "D1", "page": 1},
    "phase1_weeks": {"value": "10 weeks", "doc": "D1", "page": 2},
    "story_phase": {"value": "Phase 4", "doc": "D1", "page": 2},
    "build_budget": {"value": "$180,000", "doc": "D1", "page": 2},
    "mau": {"value": "1,500 users", "doc": "D1", "page": 2},
    "render_price": {"value": "$0.40/min", "doc": "D2", "page": 1},
    "render_seconds": {"value": "45 seconds", "doc": "D2", "page": 1},
    "voice_price": {"value": "$0.18/1,000 chars", "doc": "D2", "page": 1},
    "vision_price": {"value": "$1.20/1,000 frames", "doc": "D2", "page": 2},
    "vision_claim": {"value": "91%", "doc": "D2", "page": 2},
    "auth_price": {"value": "$0.02/user", "doc": "D2", "page": 2},
    "custom_voice_price": {"value": None},
    "age_range": {"value": "ages 8 and 17", "doc": "D3", "page": 1},
    "consent_method": {"value": "a checkbox the parent ticks on the signup page", "doc": "D3", "page": 1},
    "retention": {"value": "until the customer cancels", "doc": "D3", "page": 1},
    "isolation": {"value": "a separate database schema", "doc": "D3", "page": 1},
    "rosters": {"value": "school districts", "doc": "D3", "page": 2},
    "dpa": {"value": "none of the vendors", "doc": "D3", "page": 2},
    "school_official": {"value": None},
    "biometric_notice": {"value": None},
    "deletion_process": {"value": None},
    "agency_price": {"value": "$214,000", "doc": "D5", "page": 1, "unreadable": True},
    "agency_weeks": {"value": "30 weeks", "doc": "D5", "page": 1},
    "milestones": {"value": "5 milestones", "doc": "D4", "page": 1},
    "upfront_pct": {"value": "40%", "doc": "D4", "page": 1},
    "ip_transfer": {"value": "final payment", "doc": "D4", "page": 2},
    "acceptance": {"value": "Silence is deemed acceptance", "doc": "D4", "page": 2},
    "warranty_days": {"value": "30 days", "doc": "D4", "page": 2},
    "subcontractors": {"value": "without notice", "doc": "D4", "page": 2},
    "definition_of_done": {"value": None},
    "render_build": {"value": "$38,000", "doc": "D4", "page": 3},
    "render_hosting": {"value": "$900/month", "doc": "D4", "page": 3},
    "vision_build": {"value": "$62,000", "doc": "D4", "page": 3},
    "vision_hosting": {"value": "$1,400/month", "doc": "D4", "page": 3},
    "cameras": {"value": "12 cameras", "doc": "D6", "page": 1},
    "camera_mbps": {"value": "6 Mbps", "doc": "D6", "page": 1},
    "uplink_mbps": {"value": "50 Mbps", "doc": "D6", "page": 1},
    "remote_update": {"value": None},
    "clip_correct": {"value": "31 of 40 clips", "doc": "D7", "page": 1},
}

GUIDED_QUESTIONS = [
    "What does the render API charge per rendered minute?",
    "How many cameras are at each venue?",
    "How long is the agency's warranty?",
    "Does the agency proposal include a Definition of Done?",
    "What does custom voice cloning cost?",
]

"""Term schema: what to look for, in which document types, and how a value is read."""

import re
from dataclasses import dataclass

AGENCY = ("agency_proposal", "change_order")


def _rx(p: str) -> re.Pattern:
    return re.compile(p.replace(" ", r"\s+"), re.I)


@dataclass(frozen=True)
class Term:
    key: str
    label: str
    section: str
    dtypes: tuple[str, ...]
    query: str
    pattern: re.Pattern
    fmt: str = "{v}"
    topic: re.Pattern | None = None
    chain: bool = False
    aliases: tuple[str, ...] = ()
    eval_type: str = ""


def T(key, label, section, dtypes, query, pattern, fmt="{v}", topic=None, chain=False, aliases=(), eval_type=""):
    return Term(key, label, section, dtypes, query, _rx(pattern), fmt,
                _rx(topic) if topic else None, chain, aliases, eval_type)


R, V, P, A, E = ("roadmap",), ("vendor_pricing",), ("privacy_notes",), ("agency_proposal",), ("edge_spec",)
TERMS: list[Term] = [
    T("pilot_customers", "Pilot customers", "Roadmap", R, "pilot customers validating",
      r"with (?P<v>\d+) pilot customers", "{v} pilots", aliases=("how many pilots", "pilot customers")),
    T("stories_per_month", "Stories per pilot per month", "Roadmap", R, "stories per month each pilot produce",
      r"produce (?P<v>\d+) stories per month", "{v} stories/month per pilot", aliases=("stories per month", "how many stories")),
    T("story_seconds", "Story length", "Roadmap", R, "finished story runs seconds",
      r"story runs (?P<v>\d+) seconds", "{v} seconds", aliases=("story length", "how long is a story")),
    T("narration_chars", "Narration per story", "Roadmap", R, "characters of narration",
      r"about (?P<v>[\d,]+) characters of narration", "{v} characters", aliases=("narration length",)),
    T("frames_per_story", "Frames analysed per story", "Roadmap", R, "analysed frames athlete recognition",
      r"(?P<v>\d+) analysed frames", "{v} frames", aliases=("frames per story", "analysed frames")),
    T("phase1_weeks", "Phase 1 duration", "Roadmap", R, "phase 1 package-sales MVP weeks",
      r"MVP and takes (?P<v>\d+) weeks", "{v} weeks", aliases=("phase 1",)),
    T("story_phase", "Phase that builds story creation", "Roadmap", R, "phase story creation",
      r"(?P<v>Phase \d) is story creation", aliases=("story creation phase",)),
    T("build_budget", "Build budget", "Roadmap", R, "build budget all four phases",
      r"build budget is (?P<v>\$[\d,]+)", aliases=("build budget", "budget")),
    T("mau", "Expected monthly active users", "Roadmap", R, "monthly active users parents coaches",
      r"reach (?P<v>[\d,]+) monthly active users", "{v} users", aliases=("monthly active users", "how many users")),
    T("render_price", "Video render price", "Vendor prices", V, "render api charges per rendered minute",
      r"RenderBox charges (?P<v>\$[\d.]+) per rendered minute", "{v}/min",
      aliases=("per rendered minute", "render price", "render cost")),
    T("render_seconds", "Render time per video minute", "Vendor prices", V, "typical render time seconds",
      r"render time is (?P<v>\d+) seconds", "{v} seconds", aliases=("render time", "render latency")),
    T("voice_price", "Voice narration price", "Vendor prices", V, "speech api charges per characters narration",
      r"VoiceForge charges (?P<v>\$[\d.]+) per 1,000 characters", "{v}/1,000 chars",
      aliases=("narration price", "voice price", "text to speech price")),
    T("vision_price", "Jersey recognition price", "Vendor prices", V, "recognition api charges per frames analysed",
      r"VisionSpot charges (?P<v>\$[\d.]+) per 1,000 frames", "{v}/1,000 frames",
      aliases=("recognition price", "vision price")),
    T("vision_claim", "Recognition accuracy the vendor claims", "Vendor prices", V, "jersey-number accuracy own test set",
      r"accuracy of (?P<v>\d+) percent", "{v}%", aliases=("claimed accuracy", "vendor accuracy")),
    T("auth_price", "Sign-in price per user", "Vendor prices", V, "sign-in charges per monthly active user",
      r"GateKeep charges (?P<v>\$[\d.]+) per monthly active user", "{v}/user", aliases=("sign-in price", "auth price")),
    T("custom_voice_price", "Custom voice cloning price", "Vendor prices", V, "custom voice cloning price",
      r"custom voice[^.]*?(?P<v>\$[\d.]+)", aliases=("custom voice", "voice cloning")),
    T("age_range", "Athlete ages", "Privacy", P, "athletes between years old children",
      r"between (?P<v>\d+ and \d+) years", "ages {v}", aliases=("athlete ages", "how old are the athletes")),
    T("consent_method", "How parental consent is collected", "Privacy", P, "parental consent collected",
      r"consent is collected by (?P<v>[^.]+)", aliases=("parental consent", "consent method")),
    T("retention", "Raw video retention", "Privacy", P, "raw video kept retention",
      r"Raw video is kept (?P<v>[^.]+)", aliases=("retention", "how long is video kept")),
    T("isolation", "Customer data isolation", "Privacy", P, "customer data stored separate schema isolation",
      r"data is stored in (?P<v>[^.]+)", aliases=("data isolation", "tenant isolation")),
    T("rosters", "Where team rosters come from", "Privacy", P, "team rosters imported school districts",
      r"rosters are imported from (?P<v>[^.]+?) as", aliases=("rosters", "student records")),
    T("dpa", "Data processing agreements signed with", "Privacy", P, "data processing agreements vendors signed",
      r"signed with (?P<v>[^.]+?) yet", aliases=("data processing agreement", "dpa")),
    T("school_official", "School-official agreement (FERPA)", "Privacy", P, "school official agreement written",
      r"(?P<v>school official)", aliases=("school official",)),
    T("biometric_notice", "Biometric / face-recognition notice", "Privacy", P, "biometric face recognition notice consent",
      r"(?P<v>biometric)", aliases=("biometric",)),
    T("deletion_process", "Child data deletion process", "Privacy", P, "deletion request delete child data",
      r"(?P<v>deletion request|delete a child)", aliases=("deletion process", "delete child data")),
    T("agency_price", "Agency fixed price", "Agency proposal", AGENCY, "fixed price all four phases",
      r"fixed price for all four phases is (?P<v>\$[\d,]+)", topic=r"fixed price", chain=True,
      aliases=("agency price", "fixed price", "proposal price")),
    T("agency_weeks", "Agency delivery time", "Agency proposal", AGENCY, "delivery takes weeks start date",
      r"Delivery (?:now )?takes (?P<v>\d+) weeks", "{v} weeks", topic=r"Delivery (?:now )?takes", chain=True,
      aliases=("delivery time", "how many weeks", "timeline")),
    T("milestones", "Milestones", "Agency proposal", A, "work split into milestones",
      r"split into (?P<v>\d+) milestones", "{v} milestones", aliases=("milestones",)),
    T("upfront_pct", "Paid before work starts", "Agency proposal", A, "percent of the price due before work starts",
      r"(?P<v>\d+) percent of the price is due before work starts", "{v}%", aliases=("upfront", "payment before work")),
    T("ip_transfer", "When IP transfers to the client", "Agency proposal", A, "intellectual property transfers client",
      r"transfers to Client upon (?P<v>[^.]+)", aliases=("intellectual property", "ip ownership", "ip transfer")),
    T("acceptance", "Acceptance rule", "Agency proposal", A, "review each milestone silence deemed acceptance",
      r"(?P<v>Silence is deemed acceptance)", aliases=("acceptance",)),
    T("warranty_days", "Warranty after delivery", "Agency proposal", A, "fixes defects reported within days after final delivery",
      r"within (?P<v>\d+) days after final delivery", "{v} days", aliases=("warranty",)),
    T("subcontractors", "Subcontractors", "Agency proposal", A, "may use subcontractors notice",
      r"may use subcontractors (?P<v>without notice|with written notice)", aliases=("subcontractor",)),
    T("definition_of_done", "Definition of Done", "Agency proposal", A, "definition of done acceptance criteria",
      r"(?P<v>Definition of Done)", aliases=("definition of done",)),
    T("render_build", "Custom render pipeline: build cost", "Agency proposal", A, "custom render pipeline costs to build",
      r"render pipeline costs (?P<v>\$[\d,]+) to build", aliases=("custom render build",)),
    T("render_hosting", "Custom render pipeline: hosting per month", "Agency proposal", A, "custom render pipeline hosting per month",
      r"render pipeline costs \$[\d,]+ to build plus (?P<v>\$[\d,]+) per month hosting", "{v}/month",
      aliases=("custom render hosting",)),
    T("vision_build", "Custom recognition model: build cost", "Agency proposal", A, "custom recognition model costs to build",
      r"recognition model costs (?P<v>\$[\d,]+) to build", aliases=("custom recognition build",)),
    T("vision_hosting", "Custom recognition model: hosting per month", "Agency proposal", A,
      "custom recognition model gpu hosting per month",
      r"recognition model costs \$[\d,]+ to build plus (?P<v>\$[\d,]+) per month GPU hosting", "{v}/month",
      aliases=("custom recognition hosting",)),
    T("cameras", "Cameras per venue", "Edge network", E, "venue tripod cameras",
      r"venue has (?P<v>\d+) tripod cameras", "{v} cameras", aliases=("how many cameras", "cameras at each venue")),
    T("camera_mbps", "Stream rate per camera", "Edge network", E, "each camera streams Mbps",
      r"streams at (?P<v>\d+) Mbps", "{v} Mbps", aliases=("camera bitrate", "stream rate")),
    T("uplink_mbps", "Venue internet uplink", "Edge network", E, "venue internet uplink Mbps",
      r"uplink is (?P<v>\d+) Mbps", "{v} Mbps", aliases=("uplink",)),
    T("remote_update", "Remote update mechanism", "Edge network", E, "remote update over-the-air device software",
      r"(?P<v>over-the-air update|remote update)", aliases=("remote update", "over-the-air")),
    T("clip_correct", "Jersey numbers read correctly in the pilot clip test", "Edge network", ("clip_test",),
      "jersey numbers read correctly clips", r"read correctly in (?P<v>\d+) of 40 clips", "{v} of 40 clips",
      aliases=("clip test", "measured accuracy")),
]
BY_KEY = {t.key: t for t in TERMS}

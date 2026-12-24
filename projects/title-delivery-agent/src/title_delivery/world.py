"""Invented titles, platforms and delivery packages, plus the delivery events that arrive."""

from copy import deepcopy

TITLES = {
    "T-101": {"name": "Harbor Lights S2E01", "platform": "Stream Main", "premiere_in_h": 6,
              "rights": {"US": True, "CA": True, "MX": True}, "required_audio": ["en", "es"],
              "audio": ["en"], "caption_offset_ms": 0, "art_ratio": "16:9",
              "spare_audio": ["es"], "transcode": "ok"},
    "T-102": {"name": "The Salt Road", "platform": "Stream Main", "premiere_in_h": 30,
              "rights": {"US": True, "CA": True}, "required_audio": ["en"], "audio": ["en"],
              "caption_offset_ms": 2400, "art_ratio": "16:9", "spare_audio": [], "transcode": "ok"},
    "T-103": {"name": "Night Market", "platform": "Partner Cable", "premiere_in_h": 52,
              "rights": {"US": True}, "required_audio": ["en"], "audio": ["en"],
              "caption_offset_ms": 0, "art_ratio": "4:3", "spare_audio": [], "transcode": "ok"},
    "T-104": {"name": "Cold Open Live", "platform": "Stream Main", "premiere_in_h": 3,
              "rights": {"US": True, "CA": True}, "required_audio": ["en"], "audio": ["en"],
              "caption_offset_ms": 0, "art_ratio": "16:9", "spare_audio": [],
              "transcode": "timeout"},
    "T-105": {"name": "Paper Comets", "platform": "Stream International", "premiere_in_h": 20,
              "rights": {"US": True, "MX": False}, "required_audio": ["en", "es"],
              "audio": ["en", "es"], "caption_offset_ms": 0, "art_ratio": "16:9",
              "spare_audio": [], "transcode": "ok"},
    "T-106": {"name": "Glass Orchard", "platform": "Partner Cable", "premiere_in_h": 70,
              "rights": {"US": True}, "required_audio": ["en", "fr"], "audio": ["en"],
              "caption_offset_ms": 0, "art_ratio": "16:9", "spare_audio": [], "transcode": "ok"},
}

EVENTS = [
    {"event_id": "evt-1001", "title_id": "T-101", "kind": "delivery_rejected",
     "detail": "Spanish audio track missing from package"},
    {"event_id": "evt-1002", "title_id": "T-102", "kind": "qc_failed",
     "detail": "Captions drift from dialogue"},
    {"event_id": "evt-1003", "title_id": "T-103", "kind": "delivery_rejected",
     "detail": "Key art rejected by partner"},
    {"event_id": "evt-1004", "title_id": "T-104", "kind": "job_failed",
     "detail": "Transcode job timed out"},
    {"event_id": "evt-1005", "title_id": "T-105", "kind": "publish_blocked",
     "detail": "Publish to Mexico blocked"},
    {"event_id": "evt-1006", "title_id": "T-106", "kind": "delivery_rejected",
     "detail": "French audio track missing from package"},
]

RUNBOOK = {
    "attach_audio": "Attach the spare language track and rebuild the package.",
    "shift_captions": "Shift caption timing by the measured offset and re-run QC.",
    "crop_artwork": "Create a 16:9 key art crop. Creative must approve the crop.",
    "retry_transcode": "Resubmit the transcode job with the same idempotency key.",
    "hold_territory": "Remove the unlicensed territory and tell the rights desk.",
    "request_asset": "Ask the vendor for the missing asset. Nothing is changed.",
}


def fresh_titles() -> dict:
    return deepcopy(TITLES)

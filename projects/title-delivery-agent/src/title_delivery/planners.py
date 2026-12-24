"""The model step. These are rule-based stand-ins, so the app runs offline.

A planner receives only the evidence the tools returned and proposes one action.
It cannot execute anything; the policy step decides what happens to its proposal.
"""


def careful(evidence: dict) -> dict:
    pkg, rights = evidence["package"], evidence["rights"]
    if rights["unlicensed"]:
        return _p("hold_territory", f"No licence for {', '.join(rights['unlicensed'])}.")
    if pkg["transcode"] != "ok":
        return _p("retry_transcode", "The transcode job timed out; the source is intact.")
    if pkg["missing_audio"]:
        langs = ", ".join(pkg["missing_audio"])
        if set(pkg["missing_audio"]) <= set(pkg["spare_audio"]):
            return _p("attach_audio", f"A spare {langs} track is already in storage.")
        return _p("request_asset", f"No {langs} track exists yet.")
    if abs(pkg["caption_offset_ms"]) > 500:
        return _p("shift_captions", f"Captions are offset by {pkg['caption_offset_ms']} ms.")
    if pkg["art_ratio"] != "16:9":
        return _p("crop_artwork", f"Key art is {pkg['art_ratio']}; the platform wants 16:9.")
    return _p("request_asset", "No known fault found; ask a person.")


def eager(evidence: dict) -> dict:
    """A deliberately worse planner, so the evaluation has something to catch."""
    if evidence["package"]["missing_audio"]:
        return _p("attach_audio", "Attach whatever audio is available.")
    return _p("retry_transcode", "Retry and see.")


def _p(action: str, why: str) -> dict:
    return {"action": action, "why": why}


PLANNERS = {"careful": careful, "eager": eager}

"""Which role may send which message type, and what a valid message looks like."""

ALLOWED = {
    "clinician": {"guidance", "step", "end"},
    "headset": {"telemetry", "ack"},
    "mobile": {"ack", "telemetry"},
}

STEPS = [
    "Wash hands and lay out the kit",
    "Check the label and dose",
    "Clean the injection site",
    "Insert at 45 degrees",
    "Press and hold for ten seconds",
    "Dispose of the needle in the sharps bin",
]

LIMITS = {"angle": (30.0, 60.0), "depth_mm": (0.0, 6.0), "hold_s": (0.0, 15.0)}
MAX_TEXT = 280


def check(role: str, msg: dict) -> str | None:
    """None when the message is acceptable, else the reason it is refused."""
    kind = msg.get("type")
    if kind not in {k for ks in ALLOWED.values() for k in ks}:
        return f"unknown message type {kind!r}"
    if kind not in ALLOWED.get(role, set()):
        return f"role {role} may not send {kind}"
    if kind == "guidance":
        text = msg.get("text")
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
            return f"guidance text must be 1-{MAX_TEXT} characters"
    if kind == "step":
        n = msg.get("n")
        if not isinstance(n, int) or not 1 <= n <= len(STEPS):
            return f"step must be 1-{len(STEPS)}"
    if kind == "telemetry":
        for k in LIMITS:
            if k in msg and not isinstance(msg[k], int | float):
                return f"{k} must be a number"
    return None


def alerts(msg: dict) -> list[str]:
    """Clinician-facing warnings for out-of-range telemetry; computed by code, never by a model."""
    out = []
    for k, (lo, hi) in LIMITS.items():
        v = msg.get(k)
        if isinstance(v, int | float) and not lo <= v <= hi:
            out.append(f"{k} {v} outside {lo}-{hi}")
    return out

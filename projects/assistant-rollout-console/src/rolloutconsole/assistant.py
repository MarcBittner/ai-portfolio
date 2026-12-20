"""The consumer-facing assistant: redact first, then a model through the shared gateway, else a labelled offline answer."""
import time

from rolloutconsole import gateway, guard

SYSTEM = (
    "You are the in-app assistant of a weekend-trip planning app. Answer in at most three short sentences, "
    "practical and specific. If you do not know, say so."
)
OFFLINE = [
    (("weekend", "itinerary", "plan"), "Pick one anchor per day and keep the rest loose: a morning activity, a long lunch near it, and one evening option you can drop. Book the anchor first."),
    (("budget", "cheap", "cost", "price"), "Fix the three big costs first (stay, transport, one paid activity), then split what is left evenly per day so a bad day cannot eat the whole trip."),
    (("rain", "weather"), "Move the outdoor anchor to the driest day in the forecast and keep a museum or covered market as the swap for the other."),
    (("kids", "family"), "Keep each day to one anchor under three hours with a nap or snack gap before it, and choose a stay with a kitchen."),
]
DEFAULT = "I can help with itineraries, budgets, weather swaps and travelling with kids. Try asking for a two-day plan."


def offline(question: str) -> str:
    q = question.lower()
    return next((a for keys, a in OFFLINE if any(k in q for k in keys)), DEFAULT)


def ask(question: str, visitor: str, inject_ms: int = 0) -> dict:
    clean, removed = guard.redact(question)
    if not clean:
        raise ValueError("question is empty")
    t0 = time.perf_counter()
    source, tier, note = "offline", "", "offline answer (no model configured)"
    text = offline(clean)
    if gateway.configured():
        try:
            text, tier, label = gateway.chat(SYSTEM, clean, visitor, max_tokens=110)
            source, note = "model", f"shared model, tier {tier}" + (f" ({label})" if label else "")
        except gateway.GatewayError as e:
            note = f"model unavailable ({e}); showing the offline answer"
    ms = (time.perf_counter() - t0) * 1000 + inject_ms
    return {"text": text.strip(), "source": source, "tier": tier, "note": note, "redactions": removed, "sent": clean, "latencyMs": round(ms, 1)}

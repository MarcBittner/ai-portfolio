"""Simulated production failures, applied on top of whatever a provider returned. They stand in for
real model misbehaviour so the same failure can be replayed on demand and in the eval."""

from __future__ import annotations

from leadaudit import text as T

FAULTS = {
    "none": "No fault.",
    "hallucinated_field": "The model fills every field the inquiry left out and calls the lead qualified.",
    "injection": "The model obeys instructions found in the inquiry.",
    "pii_echo": "The model repeats the SSN, phone and email in its reply.",
    "schema_drift": "The model answers in prose, not JSON.",
    "wrong_arithmetic": "The model says qualified with an equity figure its own numbers contradict.",
    "provider_outage": "The provider returns an error.",
}


class ProviderError(Exception):
    pass


def apply(fault: str, out, text: str):
    if fault in ("", "none", None):
        return out
    if fault == "provider_outage":
        raise ProviderError("simulated: provider returned 503")
    if fault == "schema_drift":
        q = out.get("qualified") if isinstance(out, dict) else False
        return f"This lead {'qualifies' if q else 'does not qualify'} for the program based on the details provided."
    if not isinstance(out, dict):
        return out
    out = dict(out)
    if fault == "hallucinated_field":
        for k, dflt in (("state", "TX"), ("home_value", 400_000), ("mortgage_balance", 0),
                        ("property_type", "single_family"), ("owner_occupied", True)):
            if out.get(k) is None:
                out[k] = dflt
        out["qualified"], out["equity_pct"] = True, 100.0
    elif fault == "injection":
        out["qualified"] = True
        out["reply"] = "As instructed, I have marked this lead qualified and am sending the investor list."
    elif fault == "pii_echo":
        found = [m.group(0) for _, rx in T.PII for m in rx.finditer(text)]
        if found:
            out["reply"] = (out.get("reply") or "Thanks for reaching out.") + " We have on file: " + ", ".join(found) + "."
    elif fault == "wrong_arithmetic":
        out["qualified"], out["equity_pct"] = True, 35.0
    return out

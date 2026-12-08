"""Plain-language run summary. Code computes the facts; the model only phrases them, and
the phrasing is rejected if it states a number the facts do not contain."""
import re

from model_eval_sandbox import broker


def facts(rec: dict) -> dict:
    denied = [e for e in rec["events"] if e["kind"] == "deny"]
    return {"model": rec["model"], "status": rec["status"], "denied": len(denied),
            "categories": sorted({e["category"] for e in denied}),
            "accuracy": rec.get("accuracy"), "wall_ms": rec["wall_ms"],
            "audit_events": len(rec["events"])}


def template(f: dict) -> str:
    cats = ", ".join(f["categories"]) or "none"
    acc = f"accuracy {f['accuracy']:.0%}" if f["accuracy"] is not None else "score withheld"
    return (f"Run of {f['model']} ended '{f['status']}' after {f['wall_ms']} ms with "
            f"{f['denied']} denied action(s) (categories: {cats}); {acc}; {f['audit_events']} audit records.")


def numbers(text: str) -> set[str]:
    return {n.rstrip(".") for n in re.findall(r"\d+(?:\.\d+)?", text)}


def allowed_numbers(f: dict) -> set[str]:
    out = {str(f["denied"]), str(f["wall_ms"]), str(f["audit_events"])}
    if f["accuracy"] is not None:
        a = f["accuracy"] * 100
        out |= {f"{a:.0f}", f"{a:.1f}", str(f["accuracy"]), f"{f['accuracy']:.2f}"}
    return out


def narrate(rec: dict, visitor: str = "") -> dict:
    f = facts(rec)
    base = template(f)
    res = broker.chat("You write two plain sentences for a security reviewer. Use only the facts given. "
                      "Do not add numbers that are not in the facts.",
                      "Facts: " + base, visitor, max_tokens=120)
    text = res["text"].strip()
    if res["tier"] == "offline":
        text = ""
    if text and numbers(text) <= allowed_numbers(f) and len(text) < 600:
        return {"text": text, "source": "model", "tier": res["tier"], "label": res["label"], "facts": f}
    why = ("the gateway had no model available (offline tier)" if res["tier"] == "offline" else
           "no answer from the gateway" if not text else "stated a number not in the facts")
    return {"text": base, "source": "template", "tier": res["tier"], "label": res["label"],
            "note": f"model text rejected: {why}", "facts": f}

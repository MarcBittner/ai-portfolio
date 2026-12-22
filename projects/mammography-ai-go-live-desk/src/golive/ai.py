"""Customer update drafting. The model writes the note; code checks what it says."""
import json
import os
import urllib.request

SYSTEM = ("You lead an implementation team writing to a hospital's imaging IT contact about a go-live. "
          "List every open item using its title exactly as given. If there are open items, do not say the site is "
          "ready or live. Invent no dates, causes or promises. Under 90 words, plain text.")


def problem(text: str, items: list[str]) -> str:
    low = text.lower()
    left_out = [i for i in items if i.lower() not in low]
    if left_out:
        return f"Model draft left out: {', '.join(left_out)}"
    if items and any(p in low for p in ("is ready", "ready to go", "is now live", "no open items")):
        return "Model draft said the site is ready while items are open"
    if "open items:" in low or "planned go-live:" in low:
        return "Model draft repeated the request instead of writing the note"
    if items and not any(w in low for w in ("please", "can we", "could", "let us", "we need")):
        return "Model draft asked the site for nothing"
    return ""


def template(site: str, go_live: str, items: list[str]) -> str:
    if not items:
        return (f"Hello,\n\nAll go-live checks for {site} pass. We are on track for {go_live}. "
                "Please confirm the time window for the first live studies.\n\nImplementation team")
    lines = "\n".join(f"- {i}" for i in items)
    return (f"Hello,\n\nBefore {site} can go live on {go_live}, these items are still open:\n{lines}\n\n"
            "Can we book 30 minutes with your PACS administrator this week?\n\nImplementation team")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 260}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "mammography-ai-go-live-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def customer_update(site: str, go_live: str, items: list[str], visitor: str = "", chat=gateway) -> dict:
    reason = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, f"Write the email now, starting with Hello. It is about {site}, due to go live on "
                                       f"{go_live}. Still open: {'; '.join(items) or 'nothing'}.", visitor)
            reason = problem(text, items)
            if not reason:
                return {"text": text, "source": label, "checked": "Names every open item"}
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "Model unavailable"
    return {"text": template(site, go_live, items), "source": "Standard template (no model)", "checked": reason}

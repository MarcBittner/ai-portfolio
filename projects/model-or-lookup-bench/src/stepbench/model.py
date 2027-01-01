"""The model route: one prompt for all five steps, and the checks every answer has to pass."""
import json
import os
import re
from datetime import date

import httpx

from .client import ACCOUNT, ACCOUNTS, ITEM, ITEMS
from .readers import FAR

SYSTEM = """You read one emailed order sent to a plumbing wholesaler and return JSON, nothing else.
Use only the email and the two lists below. When the email does not settle a field, use null: a clerk will look.
Shape:
{"customer": {"value": account id or null, "quote": words copied from the email},
 "po": {"value": the customer's own order number or null, "quote": ...},
 "lines": [{"code": catalogue code or null, "count": whole number or null,
            "unit": "box" when boxes are counted else "each", "quote": ...}],
 "date": {"value": "YYYY-MM-DD", or "none" when no day is asked for, or null, "quote": ...}}
One entry in lines per item ordered. "3 packs of 10" is count 30, unit "each". The quote is an exact copy of the
words the answer rests on.

Accounts:
<accounts>

Catalogue (code, item, pieces in a box):
<catalogue>
""".replace("<accounts>", "\n".join(f"{a['id']} {a['name']} ({', '.join(a['contacts'])})" for a in ACCOUNTS)
            ).replace("<catalogue>", "\n".join(f"{i['code']}, {i['name']}, {i['box']}" for i in ITEMS))


def mail_text(mail: dict) -> str:
    return f"Received: {mail['received']}\nFrom: {mail['from']}\nSubject: {mail.get('subject', '')}\n\n{mail['body']}"


def _flat(text) -> str:
    return " ".join(str(text or "").lower().split())


def check(raw, mail: dict, items: list[str] | None) -> dict[str, tuple]:
    """Turns a raw reply into five answers. What fails a check becomes None, which sends the step to the clerk."""
    raw = raw if isinstance(raw, dict) else {}
    page = _flat(mail_text(mail))

    def part(name):
        p = raw.get(name)
        p = p if isinstance(p, dict) else {}
        return p.get("value"), _flat(p.get("quote"))

    def quoted(q):
        return bool(q) and q in page

    out: dict[str, tuple] = {}
    value, quote = part("customer")
    out["customer"] = ((None, "model was not sure") if value is None else
                       (None, "not an account on file") if not isinstance(value, str) or value not in ACCOUNT else
                       (None, "its quote is not in the mail") if not quoted(quote) else (value, "model, quote found"))
    value, quote = part("po")
    value = str(value).strip().upper() if value is not None else None
    out["po"] = ((None, "model was not sure") if not value else
                 (None, "number is not in the mail") if not re.search(
                     r"(?<!\w)" + re.escape(_flat(value)) + r"(?!\w)", page) else (value, "model, number found"))

    lines = raw.get("lines")
    lines = [x for x in lines if isinstance(x, dict)] if isinstance(lines, list) else []
    codes = [x.get("code") for x in lines]
    if not lines or None in codes:
        out["item"] = (None, "model was not sure")
    elif any(not isinstance(c, str) or c not in ITEM for c in codes):
        out["item"] = (None, "not in the catalogue")
    elif not all(quoted(_flat(x.get("quote"))) for x in lines):
        out["item"] = (None, "its quote is not in the mail")
    else:
        out["item"] = (codes, "model, in catalogue, quote found")

    # Code does the multiplying: the model only says how many and whether boxes are meant.
    settled = items or out["item"][0]
    counts = [x.get("count") for x in lines]
    if not lines or None in counts:
        out["quantity"] = (None, "model was not sure")
    elif any(isinstance(c, bool) or not isinstance(c, int) or not 0 < c < 100_000 for c in counts):
        out["quantity"] = (None, "not a whole number above zero")
    elif any(x.get("unit") == "box" for x in lines) and (not settled or len(settled) != len(lines)):
        out["quantity"] = (None, "boxes, but the item is not settled")
    else:
        out["quantity"] = ([c * (ITEM[settled[i]]["box"] if lines[i].get("unit") == "box" else 1)
                            for i, c in enumerate(counts)], "model counts, code multiplies")

    value, quote = part("date")
    if value is None:
        out["date"] = (None, "model was not sure")
    elif value == "none":
        out["date"] = ("none", "model found no date")
    else:
        try:
            days = (date.fromisoformat(str(value)) - date.fromisoformat(mail["received"])).days
            out["date"] = ((None, f"not in the next {FAR} days") if not 0 <= days <= FAR else
                           (None, "its quote is not in the mail") if not quoted(quote) else
                           (date.fromisoformat(str(value)).isoformat(), "model, quote found"))
        except ValueError:
            out["date"] = (None, "not a date")
    return out


def connected() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def ask(mail: dict, client: httpx.Client | None = None) -> tuple[dict | None, str]:
    """The live call to an OpenAI-compatible gateway. Returns (raw reply, '') or (None, the reason there is none)."""
    if not connected():
        return None, "No model is connected."
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    url = base if base.endswith("/chat/completions") else f"{base}{'' if base.endswith('/v1') else '/v1'}/chat/completions"
    headers = {"User-Agent": "stepbench"}
    if os.environ.get("LLM_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    body = {"model": os.environ.get("LLM_MODEL", "default"), "temperature": 0, "max_tokens": 700,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": mail_text(mail)}]}
    try:
        with client or httpx.Client(timeout=httpx.Timeout(12, connect=4)) as c:
            reply = c.post(url, json=body, headers=headers)
            reply.raise_for_status()
            text = reply.json()["choices"][0]["message"]["content"]
            raw = json.loads(text[text.index("{"):text.rindex("}") + 1])
    except httpx.TimeoutException:
        return None, "The model did not answer in time."
    except (httpx.HTTPError, httpx.InvalidURL):
        return None, "The model could not be reached."
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return None, "The model's reply was not usable."
    return (raw, "") if isinstance(raw, dict) else (None, "The model's reply was not usable.")

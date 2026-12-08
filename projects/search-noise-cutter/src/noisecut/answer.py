"""Cited answer over the kept pages. Code checks every quote against the page text."""

import json

from noisecut import gateway
from noisecut.corpus import BY_ID

TOP = 3

SYSTEM = ('Answer the question using ONLY the numbered passages. JSON only: {"claims":[{"passage":'
          '<number>,"quote":"<text copied exactly from that passage>","answer":"<one short '
          'sentence>"}]}. If the passages do not answer it, reply {"claims":[]}.')


def complete_claims(text: str) -> list[dict]:
    """Claim objects that parsed completely; a reply cut off by the token cap keeps its whole claims."""
    dec, out, i = json.JSONDecoder(), [], text.find('{"passage"')
    while i >= 0:
        try:
            obj, end = dec.raw_decode(text, i)
        except ValueError:
            break
        if isinstance(obj, dict):
            out.append(obj)
        i = text.find('{"passage"', end)
    return out


def _claim(n: int, r: dict, quote: str, text: str) -> dict | None:
    body = BY_ID[r["id"]].body
    q = quote.strip()
    start = body.lower().find(q.lower()) if q else -1
    if start < 0:
        return None
    quote = body[start:start + len(q)]
    return {"n": n, "id": r["id"], "site": r["site"], "start": start, "end": start + len(quote),
            "quote": quote, "text": text}


def claim_is_valid(c: dict) -> bool:
    return BY_ID[c["id"]].body[c["start"]:c["end"]] == c["quote"]


def extractive(results: list[dict]) -> list[dict]:
    out = []
    for r in results[:TOP]:
        p = r["passages"][0]
        out.append({"n": r["n"], "id": r["id"], "site": r["site"], "start": p["start"],
                    "end": p["end"], "quote": p["text"], "text": p["text"]})
    return out


def answer(query: str, results: list[dict], provider: str, visitor: str = "") -> dict:
    if not results:
        return {"claims": [], "text": "", "provider": {"tier": "offline", "label":
                "Nothing relevant survived the filters, so there is nothing to cite."}}
    off = {"tier": "offline", "label": "Extractive answer: best sentence of each kept page."}
    claims = extractive(results)
    prov = off
    if provider == "gateway":
        top = results[:TOP]
        prompt = "\n".join(f"[{r['n']}] " + " ".join(p["text"] for p in r["passages"]) for r in top)
        r = gateway.chat(SYSTEM, f"Question: {query}\nPassages:\n{prompt}", 220, visitor)
        if not r or not r["text"]:
            prov = {"tier": "offline", "label": (r or {}).get("label") or
                    "Gateway unreachable; extractive answer used."}
        else:
            good = []
            for c in complete_claims(r["text"]):
                try:
                    res = next(x for x in top if x["n"] == int(c["passage"]))
                    cl = _claim(res["n"], res, str(c["quote"]), str(c["answer"])[:300])
                except (KeyError, TypeError, ValueError, StopIteration):
                    continue
                if cl and claim_is_valid(cl):
                    good.append(cl)
            if good:
                claims = good
                prov = {"tier": r["tier"], "label": r["label"]}
            else:
                prov = {"tier": r["tier"], "label": "Model quotes were not found on the pages; "
                        "extractive answer used."}
    text = " ".join(f"{c['text']} [{c['n']}]" for c in claims)
    return {"claims": claims, "text": text, "provider": prov}

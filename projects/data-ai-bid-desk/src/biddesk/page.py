"""The page the client reads, in English or French. A model may write it; code checks it before it may go out."""
import json
import os
import re

import httpx

from .bid import Bid, BidError
from .engine import Plan

MAX_WORDS = 230
SYSTEM = (
    "You write a short proposal page for a client's executives. Write only in {lang}. Use only the facts given. "
    "Say what is delivered in plain words, without technical terms where a plain word exists. "
    "If a price is given, state price and weeks. State every limit exactly as worded, and that anything beyond it is "
    "agreed as a change first. If questions are given, no price: propose the discovery and list every question as worded. "
    "Never mention our costs, margin, team rates, chances or risk of loss. Never guarantee a result or an accuracy. "
    "Under 180 words. Plain text, no headings.")
INTERNAL = re.compile(
    r"\b(margins?|marges?|day rate|day cost|taux journalier|co[uû]ts? internes?|internal costs?|our costs?|nos co[uû]ts"
    r"|probabilit\w+|likelihood|odds|chances?|overruns?|d[ée]passements?|lose money|perdre de l'argent|reserve|réserve"
    r"|contingency)\b", re.IGNORECASE)
PROMISE = re.compile(
    r"\b(guarantee\w*|garanti\w*|garantiss\w*|100 ?%|error[- ]free|sans erreur|zéro erreur|never wrong|always right"
    r"|jamais d'erreur|toujours juste)", re.IGNORECASE)
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
FRENCH = {"le", "la", "les", "des", "une", "nous", "vous", "est", "et", "dans", "pour", "du", "au", "votre", "vos"}
ENGLISH = {"the", "and", "we", "you", "is", "are", "of", "to", "for", "in", "your", "with", "this", "that", "will"}


def text(obj, name: str, lang: str) -> str:
    return (getattr(obj, f"{name}_fr", "") if lang == "fr" else "") or getattr(obj, name)


def money(n: float, lang: str) -> str:
    s = f"{n:,.0f}"
    return s.replace(",", " ") + " $" if lang == "fr" else "$" + s


def tidy(n: float, lang: str) -> str:
    s = f"{n:g}"
    return s.replace(".", ",") if lang == "fr" else s


def either(items: list[str], lang: str) -> str:
    word = " ou " if lang == "fr" else " or "
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + word + items[-1]


def facts(bid: Bid, plan: Plan, advice: dict, lang: str) -> dict:
    if advice["verdict"] == "decline":
        raise BidError(["There is no page to send: no answer makes this bid hold. Change the team, scope, price or date first."])
    kept = [t for n, t in bid.tasks.items() if n not in plan.cut and t.role != "client"]
    out = {"language": "French" if lang == "fr" else "English", "project": text(bid, "title", lang),
           "need": text(bid, "about", lang), "design": text(bid.designs[plan.design], "label", lang),
           "work": [text(t, "label", lang) for t in kept],
           "left_out": [text(bid.tasks[n], "label", lang) for n in plan.cut]}
    if advice["verdict"] == "discovery":
        d = advice["discovery"]
        return out | {"discovery_days": tidy(d["days"], lang),
                      "questions": [text(bid.facts[f], "question", lang) for f in d["facts"]]}
    # What the client already told us is as much a limit as what we ask them to accept.
    told = [{"fact": f, "allowed": [i]} for f, i in plan.known]
    return out | {"price": money(plan.price, lang), "weeks": tidy(plan.deadline_weeks, lang), "limits": [
        f"{text(bid.facts[x['fact']], 'label', lang)}{' :' if lang == 'fr' else ':'} "
        f"{either([text(bid.facts[x['fact']].answers[i], 'label', lang) for i in x['allowed']], lang)}"
        for x in [*told, *advice["limits"]]]}


def template(f: dict, lang: str) -> str:
    fr = lang == "fr"
    lines = [f["project"], f["need"]]
    if "questions" in f:
        lines.append(f"Avant de fixer un prix, nous proposons {f['discovery_days']} jours de travail avec vos équipes pour répondre à ces questions :"
                     if fr else f"Before we fix a price, we propose {f['discovery_days']} days of work with your teams to answer these questions:")
        lines.append("\n".join(f"- {q}" for q in f["questions"]))
        lines.append("Ensuite, nous vous remettrons un prix fixe, une date et les conditions qui les accompagnent." if fr
                     else "After that we will give you a fixed price, a date and the conditions that go with them.")
        return "\n\n".join(lines)
    lines.append(f"Nous livrons ce travail en {f['weeks']} semaines pour {f['price']}. L'approche : {f['design'][0].lower()}{f['design'][1:]}." if fr
                 else f"We deliver this in {f['weeks']} weeks for {f['price']}. The approach: {f['design'][0].lower()}{f['design'][1:]}.")
    if f["limits"]:
        lines.append(("Ce prix repose sur ces points :" if fr else "This price rests on these points:") + "\n"
                     + "\n".join(f"- {x}" for x in f["limits"]))
        lines.append("Si l'un d'eux change, nous convenons ensemble du changement avant de poursuivre." if fr
                     else "If one of them turns out differently, we agree the change with you before going on.")
    if f["left_out"]:
        lines.append(("Non compris dans ce prix : " if fr else "Not part of this price: ") + ", ".join(f["left_out"]) + ".")
    lines.append("La qualité est mesurée sur vos propres données avant toute mise en service, et vous voyez le résultat." if fr
                 else "Quality is measured on your own data before anything goes live, and you see the result.")
    return "\n\n".join(lines)


def _flat(s: str) -> str:
    s = re.sub(r"(?<=\d)[ \u00a0\u202f,](?=\d{3}(?!\d))", "", s)
    return " ".join(s.replace("’", "'").replace("\u00a0", " ").replace("\u202f", " ").lower().split())


def check(note: str, f: dict, lang: str) -> list[dict]:
    """Codes and details; the screen words them in the reader's language."""
    flat, known = _flat(note), _flat(json.dumps(f, ensure_ascii=False))
    given = set(NUMBER.findall(known))
    strange = sorted({n for n in NUMBER.findall(flat) if n not in given})
    must = [f["price"], f["weeks"]] if "price" in f else [f["discovery_days"]]
    missing = [m for m in must if not re.search(rf"(?<!\d){re.escape(_flat(m).strip('$ '))}(?!\d)", flat)]
    missing += [x for x in f.get("limits", []) + f.get("questions", []) if _flat(x).rstrip(" ?") not in flat]
    if "questions" in f and re.search(r"\$|€|\b(dollars|euros)\b", note):
        strange.append("$")
    inside, promise = INTERNAL.search(note), PROMISE.search(note)
    words = re.findall(r"[a-zàâçéèêëîïôûùüœ]+", flat)
    fr, en = sum(w in FRENCH for w in words), sum(w in ENGLISH for w in words)
    count = len(note.split())
    return [
        {"code": "numbers", "ok": not strange, "detail": ", ".join(strange)},
        {"code": "terms", "ok": not missing, "detail": "; ".join(missing)},
        {"code": "internal", "ok": not inside, "detail": inside.group() if inside else ""},
        {"code": "promise", "ok": not promise, "detail": promise.group() if promise else ""},
        {"code": "language", "ok": (fr > en) if lang == "fr" else (en > fr), "detail": ""},
        {"code": "length", "ok": 20 <= count <= MAX_WORDS, "detail": str(count)}]


def ask_model(f: dict) -> str:
    headers = {"User-Agent": "data-ai-bid-desk"}
    if os.environ.get("LLM_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    r = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", headers=headers, timeout=httpx.Timeout(25, connect=5), json={
        "model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 500, "temperature": 0.2,
        "messages": [{"role": "system", "content": SYSTEM.format(lang=f["language"])},
                     {"role": "user", "content": json.dumps(f, ensure_ascii=False)}]})
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise ValueError("no model behind the gateway")
    return str(d["choices"][0]["message"]["content"]).strip()


def write(f: dict, lang: str, ask=ask_model) -> dict:
    refused, why = None, "no_model"
    if ask is not ask_model or os.environ.get("LLM_GATEWAY_URL"):
        try:
            note = ask(f)
            checks = check(note, f, lang)
            if all(c["ok"] for c in checks):
                return {"text": note, "source": "model", "why": "passed", "checks": checks, "refused": None}
            refused, why = {"text": note, "checks": [c for c in checks if not c["ok"]]}, "refused"
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError):
            why = "no_answer"
    note = template(f, lang)
    return {"text": note, "source": "rule", "why": why, "checks": check(note, f, lang), "refused": refused}

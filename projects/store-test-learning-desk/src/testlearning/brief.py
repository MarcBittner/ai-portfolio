"""The note a store reads. A model may write it; code decides whether it may be sent."""
import json
import os
import re

import httpx

SYSTEM = (
    "You write a short note to an online store about which A/B test to run next. Use only the facts given. "
    "Name the change exactly as given. State the expected uplift together with the low and high end of its range. "
    "Cite two or three of the given test ids as evidence. Say that a test is needed to know. "
    "Never name another store, never promise a result, never add a number that is not in the facts. "
    "Plain words, one paragraph, under 100 words, no heading.")
PROMISE = re.compile(
    r"\b(guarantee\w*|definitely|certainly|proven to|sure to|(?:will|is going to) (?:\w+ )?"
    r"(?:increase|lift|raise|add|grow|boost|improve|deliver|bring|win|earn))\b", re.IGNORECASE)
TEST_ID = re.compile(r"\bT\d{2,}\b")
NUMBER = re.compile(r"(?<![\w.])[-+−]?\d[\d,]*(?:\.\d+)?(?: ?%| ?(?:percent|per cent|pct)\b)?", re.IGNORECASE)
MAX_WORDS = 120


def pct(x: float) -> str:
    s = f"{x * 100:+.1f}"
    return "0.0%" if s in ("+0.0", "-0.0") else s + "%"


def facts(row: dict, store: dict) -> dict:
    used = [e for e in row["evidence"] if e["used"]]
    return {
        "store": store["name"], "vertical": store["vertical"], "change": row["play"],
        "expected_uplift": pct(row["uplift"]), "range_low": pct(row["low"]), "range_high": pct(row["high"]),
        "range_covers": "80%", "test_length_weeks": 4, "tests_used": len(used),
        "tests_left_out": len(row["evidence"]) - len(used),
        "smallest_change_the_test_can_show": pct(row["smallest_visible"]),
        "evidence": [{"test_id": e["test_id"], "vertical": e["vertical"], "measured": pct(e["raw"])} for e in used[:3]]}


def template(f: dict) -> str:
    seen = f["evidence"]
    basis = (f"This rests on {f['tests_used']} usable test{'s' if f['tests_used'] != 1 else ''}, the weightiest being "
             + " and ".join(f"{e['test_id']} ({e['vertical'].lower()}, {e['measured']})" for e in seen[:2]) + "."
             if seen else "No usable test of it exists yet, so this is a first look.")
    return (f"We suggest testing \"{f['change']}\" next. We expect about {f['expected_uplift']} orders per visitor, "
            f"and the honest range is {f['range_low']} to {f['range_high']}. {basis} "
            f"Your own {f['test_length_weeks']}-week test decides whether it stays.")


def check(text: str, row: dict, store: dict, store_names: list[str]) -> list[dict]:
    f = facts(row, store)
    evidence = {e["test_id"]: e for e in row["evidence"]}
    cited = set(TEST_ID.findall(text)) | {i for i in evidence if re.search(rf"(?<!\w){re.escape(i)}(?!\w)", text)}
    unusable = sorted(i for i in cited if i not in evidence or not evidence[i]["used"]
                      or (not evidence[i]["shared"] and evidence[i]["store"] != store["name"]))
    others = [n for n in store_names
              if n != store["name"] and re.search(rf"(?<!\w){re.escape(n)}(?!\w)", text, re.IGNORECASE)]
    shares = {_num(f[k]) for k in ("expected_uplift", "range_low", "range_high", "range_covers",
                                   "smallest_change_the_test_can_show")}
    counts = {str(f[k]) for k in ("test_length_weeks", "tests_used", "tests_left_out")}
    found, strange = [], set()
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        # One test's own uplift may be quoted beside its id, never as what to expect.
        here = {_num(pct(evidence[i]["raw"])) for i in cited - set(unusable) if i in sentence}
        for known in sorted([*store_names, *cited, row["play"]], key=len, reverse=True):
            sentence = re.sub(rf"(?<!\w){re.escape(known)}(?!\w)", " ", sentence, flags=re.IGNORECASE)
        numbers = [_plain(m.group()) for m in NUMBER.finditer(sentence)]
        found += numbers
        # A number without a percent sign may be a bare range end ("1.1 to 7.7%") or a count.
        strange |= {n for n in numbers if not any(_same(n, a) for a in shares | here)
                    and (n.endswith("%") or n not in counts)}
    ends = [n for n in ("range_low", "range_high") if not any(_same(x, _num(f[n])) for x in found)]
    promise = PROMISE.search(text)
    words = len(text.split())
    return [
        {"name": "Every number is backed by the evidence", "ok": not strange,
         "detail": f"Not supported here: {', '.join(sorted(strange))}" if strange else f"{len(found)} numbers checked"},
        {"name": "Both ends of the range are stated", "ok": not ends,
         "detail": f"Missing: {', '.join(f[n] for n in ends)}" if ends else f"{f['range_low']} to {f['range_high']}"},
        {"name": "Cites tests this store may learn from",
         "ok": not unusable and (bool(cited) or not f["evidence"]),
         "detail": f"May not be cited: {', '.join(unusable)}" if unusable
         else ", ".join(sorted(cited)) or ("No test cited" if f["evidence"] else "No usable test exists")},
        {"name": "Names no other store", "ok": not others,
         "detail": f"Names {', '.join(others)}" if others else "None named"},
        {"name": "Promises nothing", "ok": not promise,
         "detail": f"Says \"{promise.group()}\"" if promise else "No promise found"},
        {"name": "Names the change and stays short", "ok": row["play"].lower() in text.lower() and words <= MAX_WORDS,
         "detail": f"{words} words" if row["play"].lower() in text.lower() else f"Does not say \"{row['play']}\""}]


def _plain(written: str) -> str:
    """"1,200" is 1200 and "6 per cent" is 6%."""
    s = re.sub(r"p(er)? ?c(en)?t$", "%", written.lower())
    return s.replace(",", "").replace("−", "-").replace(" ", "")


def _num(s: str) -> float:
    return float(s.strip("%+"))


def _same(written: str, fact: float) -> bool:
    """4.3, +4.3 and a rounded 4 all state +4.3. A sign, when written, has to be right."""
    written = written.rstrip("%")
    x = float(written)
    if written[0] in "+-" and fact and (x < 0) != (fact < 0):
        return False
    return abs(abs(x) - abs(fact)) < (0.501 if "." not in written else 0.051)


def ask_model(f: dict) -> str:
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    headers = {"User-Agent": "store-test-learning-desk"}
    if os.environ.get("LLM_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    r = httpx.post(f"{base}/v1/chat/completions", headers=headers, timeout=25, json={
        "model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 300, "temperature": 0.2,
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(f)}]})
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise ValueError("no model behind the gateway")
    return str(d["choices"][0]["message"]["content"]).strip()


def write(row: dict, store: dict, store_names: list[str], ask=ask_model) -> dict:
    f = facts(row, store)
    rejected = None
    if ask is not ask_model or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text = ask(f)
            checks = check(text, row, store, store_names)
            if all(c["ok"] for c in checks):
                return {"text": text, "source": "model", "why": "Written by a language model. All checks passed.",
                        "checks": checks, "rejected": None}
            failed = [c for c in checks if not c["ok"]]
            rejected = {"text": text, "failed": failed}
            why = "Written by rule. The model's note was refused: " + "; ".join(c["detail"] for c in failed) + "."
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError, AttributeError):
            why = "Written by rule. The language model did not answer."
    else:
        why = "Written by rule. No language model is connected."
    text = template(f)
    return {"text": text, "source": "rule", "why": why, "checks": check(text, row, store, store_names),
            "rejected": rejected}

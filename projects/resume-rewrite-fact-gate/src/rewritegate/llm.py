"""Model calls to an OpenAI-compatible chat address. Code checks every answer, and plain rules answer when no model does."""
import http.client
import json
import os
import re
import threading
import time
import urllib.request
from collections import deque
from dataclasses import asdict

from .facts import CONCEPTS, Resume, check, concept_of, named, new_words, terms_said

FORMAT = ('Answer with JSON only: {"lines": ["the rewritten line", ...]}, one entry for each line, in the same order. '
          "One sentence each, under 40 words.")
PLAIN = "Plain rules, no model"
CALLS_A_MINUTE = 60
_calls: deque[float] = deque()
_lock = threading.Lock()
_down_until = 0.0


class NoModel(Exception):
    """No usable model answer. The text says why, for the screen."""


def gateway(system: str, prompt: str) -> tuple[str, str]:
    global _down_until
    base = os.environ.get("LLM_GATEWAY_URL")
    if not base:
        raise NoModel("No model is connected.")
    with _lock:
        now = time.monotonic()
        if now < _down_until:
            raise NoModel("The model did not answer a moment ago.")
        while _calls and _calls[0] < now - 60:
            _calls.popleft()
        if len(_calls) >= CALLS_A_MINUTE:
            raise NoModel("The model is busy. Try again in a minute.")
        _calls.append(now)
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": 700}
    if model := os.environ.get("LLM_MODEL"):
        body["model"] = model
    req = urllib.request.Request(base.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "user-agent": "resume-rewrite-fact-gate"})
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "25"))) as r:
            d = json.load(r)
        if d.get("x_tier") == "offline":
            raise ValueError("offline tier")
        text = d["choices"][0]["message"]["content"]
        if not isinstance(text, str):
            raise TypeError("no text")
        return text, str(d.get("x_label") or d.get("model") or "Language model")[:80]
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        with _lock:
            _down_until = time.monotonic() + 15
        raise NoModel("The model did not answer.") from e


def _json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        d = json.loads(m[0]) if m else None
    except ValueError:
        d = None
    if not isinstance(d, dict):
        raise NoModel("The model answered in the wrong shape.")
    return d


def _ask(resume: Resume, lines: list[int], job: str, prompt: str, chat, extra: str = "") -> tuple[list[str], str]:
    listed = "\n".join(f"{n}. {resume.lines[i].text}" for n, i in enumerate(lines, 1))
    text, label = chat(f"{prompt.strip()}\n\n{FORMAT}",
                       f"RESUME\n{resume.full_text()}\n\nJOB\n{job}\n\nLINES TO REWRITE\n{listed}{extra}")
    got = _json(text).get("lines")
    if not isinstance(got, list) or len(got) != len(lines) or not all(
            isinstance(x, str) and 0 < len(x.strip()) <= 600 for x in got):
        raise NoModel("The model answered in the wrong shape.")
    return [" ".join(x.split()) for x in got], label


def plain_rewrite(resume: Resume, line: int, terms: list[str]) -> str:
    """Swaps in the job's own wording where the line already proves it. Adds nothing else."""
    source = text = resume.lines[line].text
    for term in terms:
        concept = concept_of(term)
        if not concept or terms_said(text, [term]):
            continue
        for name, a, b in named(text):
            if name == concept:
                text = text[:a] + term + text[b:]
                break
            if concept in CONCEPTS[name][2]:
                text = f"{text[:b]} ({term}){text[b:]}"
                break
    return source if check(resume, text, terms, line) else text


def run_prompt(resume: Resume, job: str, terms: list[str], prompt: str, chat=gateway) -> dict:
    """What a prompt writes, before any check, so that the test set sees its faults."""
    lines = list(range(min(2, len(resume.lines))))
    began = time.monotonic()
    try:
        texts, label = _ask(resume, lines, job, prompt, chat)
        return {"texts": texts, "source": label, "model": True, "note": "", "seconds": round(time.monotonic() - began, 1)}
    except NoModel as e:
        return {"texts": [plain_rewrite(resume, i, terms) for i in lines], "source": PLAIN, "model": False,
                "note": str(e), "seconds": None}


def tailor(resume: Resume, line: int, job: str, terms: list[str], prompt: str, watch=(), chat=gateway) -> dict:
    """One guarded rewrite: write, check, ask once more with the faults named, then keep the person's own words."""
    attempts: list[dict] = []
    extra, label = "", PLAIN
    source = resume.lines[line].text
    try:
        for _ in range(2):
            (text,), label = _ask(resume, [line], job, prompt, chat, extra)
            found = check(resume, text, terms, line, watch)
            attempts.append({"text": text, "findings": [asdict(f) for f in found]})
            bad = [f for f in found if f.level == "invented"]
            if not bad:
                return {"text": text, "source": label, "model": True, "attempts": attempts, "note": "Passed the check."}
            extra = "\n\nYOUR LAST ANSWER INVENTED FACTS. Remove these:\n" + "\n".join(f"- {f.text}: {f.why}" for f in bad)
        return {"text": source, "source": f"{label}, refused twice", "model": True, "attempts": attempts,
                "note": "Both answers invented a fact, so the applicant keeps their own words."}
    except NoModel as e:
        return {"text": plain_rewrite(resume, line, terms), "source": PLAIN, "model": False, "attempts": attempts,
                "note": str(e)}


JUDGE = ("You check a rewritten resume line against the resume. List every claim in the rewrite that the resume does not "
         'support. Answer with JSON only: {"claims": [{"words": "exact words copied from the rewrite", '
         '"supported": true or false, "quote": "exact words copied from the resume, or empty", "why": "one short sentence"}]}')


def second_reading(resume: Resume, line: int, text: str, terms: list[str], chat=gateway) -> dict:
    """A model's opinion on a doubtful line. Quotes that are not in the texts are thrown out. A person still decides."""
    try:
        answer, label = chat(JUDGE, f"RESUME\n{resume.full_text()}\n\nORIGINAL LINE\n{resume.lines[line].text}\n\nREWRITE\n{text}")
        claims = _json(answer).get("claims")
        if not isinstance(claims, list):
            raise NoModel("The model answered in the wrong shape.")
        kept, dropped = [], 0
        for c in claims[:12]:
            words, quote = (c.get("words"), c.get("quote") or "") if isinstance(c, dict) else (None, "")
            real = isinstance(words, str) and words.strip() and words.strip().lower() in text.lower()
            if c_ok := real and isinstance(c.get("supported"), bool) and isinstance(quote, str):
                c_ok = not c["supported"] or (len(quote.split()) > 0 and quote.strip().lower() in resume.full_text().lower())
            if c_ok:
                kept.append({"words": words.strip(), "supported": c["supported"], "quote": quote.strip() if c["supported"] else "",
                             "why": str(c.get("why") or "")[:200]})
            else:
                dropped += 1
        if not kept:
            raise NoModel("The model gave no claim that could be checked.")
        return {"source": label, "model": True, "claims": kept, "dropped": dropped, "note": ""}
    except NoModel as e:
        own = resume.lines[line].text
        claims = [{"words": f.text, "supported": False, "quote": "", "why": f.why}
                  for f in check(resume, text, terms, line) if f.level == "invented"]
        claims += [{"words": w, "supported": False, "quote": "",
                   "why": f"Not in the resume line, which says: {own}"} for w in new_words(resume, line, text, terms)]
        return {"source": PLAIN, "model": False, "claims": claims, "dropped": 0, "note": str(e)}


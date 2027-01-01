"""The note to the field engineer. Code writes the orders; a model may write only the explanation, and code checks it."""
import os
import re
from threading import BoundedSemaphore

import httpx

PHRASE = {"go_live": "go live", "beside": "run beside", "hold": "hold"}
ORDER = {
    "go_live": "GO LIVE: install the model and let it stop tools.",
    "beside": "RUN BESIDE: install the model, let it log, let today's limits stop the tools.",
    "hold": "HOLD: do not install the model.",
}
OTHER_WORDS = {
    "go_live": r"\bgo(es|ing)? live\b",
    "beside": r"\brun(s|ning)? beside\b",
    "hold": r"\b(hold|on hold|held|do not install)\b",
}
NUMBER_WORDS = (r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozen|hundred|thousand|half|third|"
                r"quarter|twice|double|triple|percent)\b")
SYSTEM = (
    "You write to a field applications engineer in a chip factory. In two or three short plain sentences, explain the "
    "decision below. Use its exact words for the decision: {phrase}. Use only numbers that are in the facts, written as "
    "digits. Do not add advice, dates, causes or names. No greeting. Under 70 words.")
MAX_WORDS = 90
_slots = BoundedSemaphore(4)



def facts(site: dict) -> list[str]:
    out = [f"Site: {site['site']}", f"Decision: {PHRASE[site['verdict']]}", f"Reason: {site['reason']}",
           f"Next step: {site['step']}", f"Alarm level: {site['setting']['level']:.2f}"]
    if site["model"]:
        out.append(f"In lots the model never saw: {site['faulty']} faulty wafers. The model let {site['model']['missed']} "
                   f"through, today's limits {site['limits']['missed']}.")
        out.append(f"False stops: model {site['model']['false']}, today's limits {site['limits']['false']}.")
    return out


def explanation(site: dict) -> str:
    text = f"We say {PHRASE[site['verdict']]}. {site['reason']}"
    if site["model"] and site["blocked_by"] != "misses":
        text += (f" On {site['faulty']} faulty wafers in lots it never saw, the model let {site['model']['missed']} through "
                 f"and today's limits {site['limits']['missed']}.")
    return text


def orders(site: dict, max_false_per_100: float) -> list[str]:
    out = [ORDER[site["verdict"]]]
    if site["verdict"] != "hold":
        out.append(f"Set the alarm level to {site['setting']['level']:.2f}.")
    if site["verdict"] == "go_live":
        out.append(f"Put today's limits back in charge if a chamber has more than {max_false_per_100:g} false stops "
                   "in 100 good wafers.")
    else:
        out.append(f"Next, {site['who'].lower()}: {site['step']}")
    return out


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def problem(text: str, site: dict, other_sites: list[str]) -> str:
    """Why this text may not be shown, or an empty string."""
    low = text.lower()
    if not text.strip():
        return "it was empty"
    if len(text.split()) > MAX_WORDS:
        return "it was too long"
    if not re.search(OTHER_WORDS[site["verdict"]], low):
        return "it did not state the decision"
    for verdict, words in OTHER_WORDS.items():
        if verdict != site["verdict"] and re.search(words, low):
            return f'it also said "{PHRASE[verdict]}"'
    if re.search(r"\b(not|never|don't|cannot|can't) (yet )?" + OTHER_WORDS[site["verdict"]].removeprefix(r"\b"), low):
        return "it turned the decision around"
    unknown = sorted(_numbers(text) - _numbers("\n".join(facts(site))))
    if unknown:
        return f"it used a number that is not in the facts: {unknown[0]}"
    word = re.search(NUMBER_WORDS, low)
    if word:
        return f'it wrote a number as a word: "{word[0]}"'
    for name in other_sites:
        if name.lower() in low and name.lower() not in site["site"].lower():
            return "it named another site"
    return ""


def gateway(system: str, prompt: str) -> str:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1") + "/v1/chat/completions"
    headers = {"authorization": f"Bearer {os.environ['LLM_API_KEY']}"} if os.environ.get("LLM_API_KEY") else {}
    reply = httpx.post(url, headers=headers, timeout=httpx.Timeout(15, connect=4), json={
        "model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 220, "temperature": 0.2,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]})
    reply.raise_for_status()
    return str(reply.json()["choices"][0]["message"]["content"]).strip()


def write(site: dict, other_sites: list[str], max_false_per_100: float, chat=gateway) -> dict:
    out = {"site": site["site"], "orders": orders(site, max_false_per_100), "explanation": explanation(site),
           "written_by": "rules", "why_rules": "No language model is connected."}
    if chat is gateway and not os.environ.get("LLM_GATEWAY_URL"):
        return out
    if not _slots.acquire(blocking=False):
        return out | {"why_rules": "The language model is busy."}
    try:
        text = chat(SYSTEM.format(phrase=PHRASE[site["verdict"]]), "\n".join(facts(site)))
    except (httpx.HTTPError, httpx.InvalidURL, KeyError, IndexError, TypeError, ValueError):
        return out | {"why_rules": "The language model did not answer."}
    finally:
        _slots.release()
    bad = problem(text, site, other_sites)
    if bad:
        return out | {"why_rules": f"The model's text was thrown away: {bad}."}
    return out | {"explanation": text, "written_by": "model", "why_rules": ""}

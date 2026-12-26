"""The data note that goes out with a version. A model may word it; it is given counts and never a transcript."""
import json
import os
import re
import threading
import time

import httpx

SYSTEM = (
    "You write the data note for a new version of a training dataset, for the engineers who will train on it. "
    "Use only the facts given as JSON. Cover, in this order: what changed and why, what is held back and why that "
    "matters, and whether test scores can still be compared. Write every number as digits, exactly as "
    "given. Do not calculate new numbers. Plain words, no headings, no list, under 130 words.")
MAX_CALLS_PER_HOUR = 60
_calls: list[float] = []
_lock = threading.Lock()
WORDS = ("two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
         "eighteen nineteen twenty")
SPELLED = {w: n for n, w in enumerate(WORDS.split(), 2)}


def facts(cut):
    v, d = cut["version"], cut["diff"]
    codes = {line["name"]: dict(training_before=line["train"]["before"], training_now=line["train"]["after"],
                                of_the_old_ones_on_the_wrong_person=line["train"]["wrong"])
             for line in cut["table"] if line["train"]["before"] or line["train"]["after"]}
    return dict(version=v["id"], made_from=v["parent"], rows_before=d["before"], rows_now=d["after"],
                turns_that_became_two_rows=d["extra"],
                rows_with_a_new_speaker=d["speaker"], rows_with_a_new_code=d["code"], rows_held_back=len(v["held"]),
                rows_left_out=len(v["left_out"]), test_sessions_changed=v["test_changed"],
                test_rows_held_back=v["test_waiting"], codes=codes)


def plain(f):
    rare = f["codes"].get("Suicidal ideation, disclosed")
    text = (f"Version {f['version']} replaces {f['made_from']}. The old version had speaker labels that the recordings "
            f"do not support. {f['rows_with_a_new_speaker']} rows now carry a different speaker and "
            f"{f['rows_with_a_new_code']} a different code. It has {f['rows_now']} rows; "
            f"the old one had {f['rows_before']}.")
    are = "was" if rare and rare["of_the_old_ones_on_the_wrong_person"] == 1 else "were"
    if rare:
        text += (f" Training examples of disclosed suicidal ideation went from {rare['training_before']} to "
                 f"{rare['training_now']}; {rare['of_the_old_ones_on_the_wrong_person']} of the old ones {are} on "
                 "the wrong person.")
    if f["rows_held_back"]:
        one = f["rows_held_back"] == 1
        text += (f"\n\n{f['rows_held_back']} {'row is' if one else 'rows are'} held back until an expert has judged "
                 f"{'it. It is not a negative' if one else 'them. They are not negatives'}. "
                 f"Do not train on {'it as an unlabelled turn' if one else 'them as unlabelled turns'}.")
    if f["rows_left_out"]:
        rows = "row is" if f["rows_left_out"] == 1 else "rows are"
        text += f"\n\n{f['rows_left_out']} {rows} left out, by choice or because someone else was speaking."
    changed = f["test_sessions_changed"]
    text += (f"\n\nThe test split changed ({', '.join(changed)}). Scores measured on the old version cannot be "
             "compared with new ones: score the current model again on this version first." if changed else
             "\n\nThe test split did not change, so test scores can be compared.")
    return text


def problem(text, f):
    """Why a model's note may not be shown, or an empty string."""
    allowed = set(re.findall(r"\d+", json.dumps(f)))
    bare = text.replace(f["version"], " ").replace(f["made_from"], " ")
    used = re.findall(r"\d+(?:\.\d+)?", bare)
    used += [str(SPELLED[w]) for w in re.findall(r"[a-z]+", bare.lower()) if w in SPELLED]
    strange = [n for n in used if n not in allowed]
    if strange:
        return f"it used the number {strange[0]}, which is not in the data"
    if "%" in bare or "percent" in bare.lower():
        return "it gave a percentage, and none was in the data"
    if len(text.split()) > 200 or len(text) < 80:
        return "it was too long or too short"
    if f["rows_held_back"] and not (str(f["rows_held_back"]) in used and re.search(r"held|hold", bare.lower())):
        return "it did not say how many rows are held back"
    missing = [s for s in f["test_sessions_changed"] if s not in text]
    if missing:
        return f"it did not say that test session {missing[0]} changed"
    return ""


def ask_model(f):
    with _lock:
        now = time.monotonic()
        _calls[:] = [t for t in _calls if now - t < 3600]
        if len(_calls) >= MAX_CALLS_PER_HOUR:
            raise RuntimeError("busy")
        _calls.append(now)
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(f)}],
            "max_tokens": 400}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    headers = {"authorization": f"Bearer {key}"} if (key := os.environ.get("LLM_API_KEY")) else {}
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    r = httpx.post(url, json=body, headers=headers, timeout=float(os.environ.get("LLM_TIMEOUT", "20")))
    r.raise_for_status()
    d = r.json()
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return str(d["choices"][0]["message"]["content"]).strip()


def write(cut, ask=ask_model):
    f = facts(cut)
    if ask is ask_model and not os.environ.get("LLM_GATEWAY_URL"):
        return dict(text=plain(f), by="rules", why="No language model is connected, so fixed rules wrote this note.")
    try:
        text = ask(f)
    except (httpx.HTTPError, httpx.InvalidURL, RuntimeError, KeyError, IndexError, TypeError, ValueError):
        return dict(text=plain(f), by="rules", why="The language model did not answer, so fixed rules wrote this note.")
    fault = problem(text, f)
    if fault:
        return dict(text=plain(f), by="rules",
                    why=f"The language model's note was not used: {fault}. Fixed rules wrote this one.")
    return dict(text=text, by="model", why="A language model wrote this note from the counts alone. Code compared its "
                                            "numbers with the data. Read the wording yourself.")

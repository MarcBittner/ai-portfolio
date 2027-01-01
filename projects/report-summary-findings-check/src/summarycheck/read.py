"""Read one sentence into items: a recorded answer, a live model, or plain rules."""

import json
import logging
import os
import re
import urllib.request
from http.client import HTTPException
from pathlib import Path

DATA = Path(__file__).parent / "data"
log = logging.getLogger(__name__)
FINDINGS = ["fracture", "nodule", "mass", "cyst", "stone", "effusion", "pneumothorax", "consolidation", "atelectasis", "embolism", "thrombosis", "haemorrhage", "infarct", "aneurysm", "dissection", "free_gas", "obstruction", "appendicitis", "tear", "swelling", "enlargement", "degeneration", "hernia", "normal", "abnormality", "other"]
ORGANS = ["lung", "pleura", "heart", "pulmonary_artery", "aorta", "lymph_node", "rib", "liver", "gallbladder", "spleen", "pancreas", "kidney", "ureter", "bladder", "appendix", "bowel", "belly", "uterus", "ovary", "thyroid", "brain", "skull", "spine", "neck", "shoulder", "wrist", "hip", "knee", "ankle", "leg_vein", "soft_tissue", "other", "unknown"]
SIDE_WORDS = {"left": r"\b(left|lt|lft|lfet|letf|elft|both|either|bilateral)",
              "right": r"\b(right|rt|rigth|rihgt|rgiht|irght|both|either|bilateral)",
              "both": r"\b(both|either|bilateral|lungs|bases|kidneys|ovaries|hips|knees|wrists|ankles|shoulders)\b|left.*right|right.*left"}


def validate(items, sentence):
    """The items if every claim in them is backed by the sentence's own words, else None."""
    if not isinstance(items, list) or len(items) > 12:
        return None
    for item in items:
        try:
            if (item["finding"] not in FINDINGS or item["organ"] not in ORGANS
                    or item["side"] not in ("left", "right", "both", "none")
                    or item["status"] not in ("present", "absent", "uncertain")):
                return None
            if not item["quote"] or item["quote"] not in sentence:
                return None
            if item["side"] != "none" and not re.search(SIDE_WORDS[item["side"]], sentence, re.IGNORECASE):
                return None
            if item["side"] == "none" and side_of(item["quote"]) in ("left", "right"):
                return None
            for size in item["sizes"]:
                number = f"{float(size['value']):g}"
                unit = size["unit"]
                if unit not in ("mm", "cm") or size["when"] not in ("now", "before"):
                    return None
                pattern = rf"(?<![\d.]){re.escape(number)}(\.0)?(\s*x\s*[\d.]+)?\s*{unit}\b"
                if not re.search(pattern, sentence, re.IGNORECASE):
                    return None
        except (KeyError, TypeError, ValueError):
            return None
    return items


def ask_model(sentence):
    body = {"model": os.environ.get("LLM_MODEL", "default"), "temperature": 0, "messages": [
        {"role": "system", "content": (DATA / "prompt.txt").read_text()
         + '\nThis time there is one line only. Answer {"items": [...]} for it.'},
        {"role": "user", "content": sentence}]}
    headers = {"Content-Type": "application/json"}
    if os.environ.get("LLM_API_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["LLM_API_KEY"]
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    if not url.endswith("/chat/completions"):
        url += "/chat/completions" if url.endswith("/v1") else "/v1/chat/completions"
    request = urllib.request.Request(url, json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=20) as response:
        content = json.load(response)["choices"][0]["message"]["content"]
    return re.sub(r"^```(json)?|```$", "", content.strip()).strip()


def read_sentence(sentence, recorded):
    """(items, source) where source is recorded, live or rules."""
    if sentence in recorded:
        return recorded[sentence], "recorded"
    if os.environ.get("LLM_GATEWAY_URL"):
        try:
            items = validate(json.loads(ask_model(sentence))["items"], sentence)
            if items is not None:
                return items, "live"
        except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError) as error:
            log.warning("model call failed, plain rules used: %s", type(error).__name__)
    return rules_read(sentence), "rules"


# The plain rules: word lists. They read less than a model and the screen says when they were used.
KINDS = [
    ("free_gas", r"free (gas|air)"), ("pneumothorax", r"pneumothorax|collapsed lung"),
    ("embolism", r"embol\w*|(?<!vein )(blood )?clots? in (the |a )?(left |right )?(pulmonary|lung)"),
    ("thrombosis", r"thrombos\w*|(deep )?vein (blood )?clot"), ("haemorrhage", r"ha?emorrhage|bleed\w*"),
    ("infarct", r"infarct\w*|stroke"), ("dissection", r"dissection"), ("aneurysm", r"aneurysm\w*"),
    ("effusion", r"effusions?"), ("consolidation", r"consolidation|pneumonia"), ("atelectasis", r"atelectasis"),
    ("appendicitis", r"appendicitis"), ("obstruction", r"obstruction"), ("fracture", r"fractur\w*"),
    ("nodule", r"nodules?"), ("mass", r"\bmass(es)?\b|tumou?r|fibroid"), ("cyst", r"\bcysts?\b"),
    ("stone", r"\bstones?\b|gallstones?|calcul\w*|cholelithiasis"), ("tear", r"\btears?\b"),
    ("swelling", r"swelling|swollen|hydronephrosis"), ("enlargement", r"enlarg\w*|cardiomegaly|hepatomegaly"),
    ("degeneration", r"degenerat\w*"), ("hernia", r"hernia"), ("abnormality", r"abnormality"),
    ("normal", r"\b(normal|clear|intact|unremarkable)\b"),
]
ORGAN_WORDS = [
    ("pulmonary_artery", r"pulmonary (arter|embol)|lung arter"), ("lymph_node", r"lymph"), ("leg_vein", r"\bleg"),
    ("gallbladder", r"gall|cholelith"), ("liver", r"liver|hepat"), ("spleen", r"spleen"), ("pancreas", r"pancrea"),
    ("ureter", r"ureter"), ("kidney", r"kidney|renal|hydronephrosis"), ("bladder", r"bladder"),
    ("appendix", r"appendi"), ("bowel", r"bowel"), ("uterus", r"uter"), ("ovary", r"ovar"), ("thyroid", r"thyroid"),
    ("skull", r"skull fracture"), ("brain", r"brain|intracranial|inside the skull|\bhead\b"), ("rib", r"\bribs?\b"),
    ("spine", r"spine|lumbar|vertebr"), ("wrist", r"wrist"), ("shoulder", r"shoulder|humerus|upper arm"),
    ("hip", r"\bhips?\b"), ("knee", r"knee|cartilage"), ("ankle", r"ankle"), ("heart", r"heart|cardia|cardio"),
    ("aorta", r"aort"), ("pleura", r"pleura|pneumothorax"), ("lung", r"lung|lobe|pneumonia|\bbas(e|al)"),
    ("belly", r"belly|abdom"), ("neck", r"\bneck\b"),
]
DEFAULT_ORGAN = {"effusion": "pleura", "pneumothorax": "pleura", "embolism": "pulmonary_artery",
                 "consolidation": "lung", "atelectasis": "lung", "appendicitis": "appendix", "free_gas": "belly"}
UNSURE = r"cannot be (excluded|ruled out)|not (excluded|ruled out)|possibl\w|\bmay\b|suspect|probabl|equivocal|\?"


LEFT = r"\b(left|lt|lft|lfet|letf|elft)\b"
RIGHT = r"\b(right|rt|rigth|rihgt|rgiht|irght)\b"


def side_of(text):
    left, right = re.search(LEFT, text, re.IGNORECASE), re.search(RIGHT, text, re.IGNORECASE)
    if re.search(r"bilateral|\bboth\b|\beither\b", text, re.IGNORECASE) or (left and right):
        return "both"
    return "left" if left else "right" if right else "none"


def rules_read(sentence):
    items, seen = [], set()
    clauses = re.split(r";|\.\s|\bbut\b|, and\b|\band (?=no\b)|, (?=no\b)", sentence)
    for clause in (c.strip(" .") for c in clauses):
        hits = [(kind, m) for kind, pattern in KINDS for m in re.finditer(pattern, clause, re.IGNORECASE)]
        # "normal" is a finding of its own only when the clause names nothing else.
        if any(kind != "normal" for kind, _ in hits):
            hits = [(k, m) for k, m in hits if k != "normal"]
        for kind, match in sorted(hits, key=lambda h: h[1].start()):
            if kind in seen and kind != "nodule":
                continue
            seen.add(kind)
            if re.search(UNSURE, clause, re.IGNORECASE):
                status = "uncertain"
            elif (re.search(r"\b(no|without|free of|negative for)\b", clause[:match.start()], re.IGNORECASE)
                  and kind != "free_gas") or re.search(r"\bno (evidence of )?free|\bnot (enlarged|seen|present)|"
                                                       r"resolved|no longer", clause, re.IGNORECASE):
                status = "absent"
            else:
                status = "present"
            organ = next((o for o, p in ORGAN_WORDS if re.search(p, clause, re.IGNORECASE)), None) or next(
                (o for o, p in ORGAN_WORDS if re.search(p, sentence, re.IGNORECASE)), DEFAULT_ORGAN.get(kind, "unknown"))
            if kind in ("effusion", "pneumothorax"):
                organ = "pleura"
            side = side_of(clause)
            items.append({"finding": kind, "organ": organ, "side": side if side != "none" else side_of(sentence),
                          "status": status, "sizes": [], "quote": clause})
    for size in re.finditer(r"(\d+(?:\.\d+)?)(?:\s*x\s*(\d+(?:\.\d+)?))?\s*(mm|cm)\b", sentence, re.IGNORECASE):
        if not items:
            break
        when = "before" if re.search(r"\b(previously|from|was|prior|before)\s+(a\s+)?$",
                                     sentence[:size.start()], re.IGNORECASE) else "now"
        # A size belongs to the item whose quoted words contain it.
        target = next((i for i in items if size.group(0) in i["quote"]), items[0])
        for value in filter(None, size.group(1, 2)):
            target["sizes"].append({"value": float(value), "unit": size.group(3).lower(), "when": when})
    return items

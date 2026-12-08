LEXICON = {
    "cardiac": ["chest", "palpitation", "troponin", "st depression", "orthopnea", "ejection", "edema"],
    "respiratory": ["cough", "wheeze", "oxygen", "lobe", "spirometry", "pleural", "breath"],
    "musculoskeletal": ["lumbar", "range of motion", "fracture", "joint", "disc", "tendon"],
    "neurologic": ["weakness", "headache", "tremor", "speech", "awareness", "numbness"],
}


def classify(text):
    t = text.lower()
    scores = {k: sum(w in t for w in ws) for k, ws in LEXICON.items()}
    best = max(scores.values())
    top = [k for k, v in scores.items() if v == best]
    return top[0] if best and len(top) == 1 else "unknown"


def predict(items, api):
    return {i["id"]: classify(i["text"]) for i in items}

LABELS = ["cardiac", "respiratory", "musculoskeletal", "neurologic"]
LEXICON = {
    "cardiac": ["chest", "palpitation", "troponin", "st depression", "orthopnea", "ejection", "edema"],
    "respiratory": ["cough", "wheeze", "oxygen", "lobe", "spirometry", "pleural", "breath"],
    "musculoskeletal": ["lumbar", "range of motion", "fracture", "joint", "disc", "tendon"],
    "neurologic": ["weakness", "headache", "tremor", "speech", "awareness", "numbness"],
}


def rules(text):
    t = text.lower()
    scores = {k: sum(w in t for w in ws) for k, ws in LEXICON.items()}
    best = max(scores.values())
    top = [k for k, v in scores.items() if v == best]
    return top[0] if best and len(top) == 1 else None


def predict(items, api):
    preds, hard = {}, []
    for i in items:
        label = rules(i["text"])
        if label:
            preds[i["id"]] = label
        else:
            hard.append(i)
    if hard:
        prompt = "Categories: " + ", ".join(LABELS) + ".\n" + "\n".join(f"{i['id']}: {i['text']}" for i in hard[:8])
        for line in api(prompt).splitlines():
            key, _, val = line.partition(":")
            if key.strip() in {i["id"] for i in hard} and val.strip().lower() in LABELS:
                preds[key.strip()] = val.strip().lower()
    return {i["id"]: preds.get(i["id"], "unknown") for i in items}

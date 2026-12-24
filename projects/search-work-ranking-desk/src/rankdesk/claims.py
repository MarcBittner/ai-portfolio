"""First sort of wording by claims risk, before anyone writes the page. It does not replace the claims team."""
import re

DISEASES = (r"diabet\w*|prediabet\w*|cancers?|tumou?rs?|arthritis|hypertension|high blood pressure|high cholesterol|"
            r"fatty liver|nafld|insulin resistance|heart disease|heart attacks?|strokes?|alzheimer\S*|dementia|"
            r"depression|anxiety disorders?|adhd|autism|osteoporosis|osteoarthritis|gout|kidney stones?|kidney disease|"
            r"ibs|crohn\S*|colitis|asthma|eczema|psoriasis|migraines?|epilepsy|covid(?:-19)?|flu|influenza|"
            r"infections?|obesity|anemia|pcos|thyroid disease|hypothyroidism|insomnia|parkinson\S*|lupus|"
            r"hepatitis|ulcers?")
ACTIONS = (r"treat(?:s|ed|ing|ment)?|cur(?:e|es|ed|ing)|prevent(?:s|ed|ing|ion)?|revers(?:e|es|ed|ing|al)|"
           r"heal(?:s|ed|ing)?|diagnos(?:e|es|ing)|mitigat(?:e|es|ing)|eliminat(?:e|es|ing)|get(?:s|ting)? rid of|"
           r"stop(?:s|ping)?|fight(?:s|ing)?|fix(?:es|ing)?|beat(?:s|ing)?|end(?:s|ing)?")
DRUGS = (r"ozempic|wegovy|mounjaro|semaglutide|glp-1|metformin|statins?|insulin injections?|adderall|xanax|ibuprofen|"
         r"antidepressants?|blood thinners?|prescription(?: drugs?| medication)?")
ABSOLUTE = (r"clinically proven|scientifically proven|proven to|guaranteed?|miracle|100% effective|doctor[- ]approved|"
            r"no side effects|risk[- ]free|instant(?:ly)?")
FUNCTION = (r"support(?:s|ing)?|promot(?:e|es|ing)|maintain(?:s|ing)?|boost(?:s|ing)?|help(?:s|ing)?|improv(?:e|es|ing)|"
            r"strengthen(?:s|ing)?|balanc(?:e|es|ing)|enhanc(?:e|es|ing)|calm(?:s|ing)?|reduc(?:e|es|ing)|"
            r"lower(?:s|ing)?|reliev(?:e|es|ing)")
DISCLAIMER = re.compile(
    r"(?:these statements? (?:have|has) not been evaluated by the food and drug administration\.?\s*)?"
    r"(?:this product is )?not intended to diagnose,?\s*treat,?\s*cure,?\s*(?:or|and)\s*prevent any disease\.?", re.IGNORECASE)
NEAR = 60


def _all(pattern: str, text: str) -> list[re.Match]:
    return list(re.finditer(rf"(?<![\w-])(?:{pattern})(?![\w])", text, re.IGNORECASE))


def check(text: str, sells: bool) -> dict:
    """level: clear, review (claims team must sign it) or stop (cannot go out as written)."""
    body = DISCLAIMER.sub(" ", text.replace("\u2019", "'"))
    found: list[dict] = []

    def add(level: str, phrase: str, why: str) -> None:
        if not any(f["phrase"].lower() == phrase.lower() and f["level"] == level for f in found):
            found.append({"level": level, "phrase": phrase.strip(), "why": why})

    diseases, actions = _all(DISEASES, body), _all(ACTIONS, body)
    pairs = [(a, d) for d in diseases for a in actions
             if max(a.start(), d.start()) - min(a.end(), d.end()) <= NEAR
             and not re.search(r"[.!?]\s", body[min(a.end(), d.end()):max(a.start(), d.start())])]
    for a, d in pairs:
        phrase = body[min(a.start(), d.start()):max(a.end(), d.end())]
        if sells:
            add("stop", phrase, "Says a product acts on a disease. A supplement may not claim that.")
        else:
            add("review", phrase, "Says something acts on a disease. The medical reviewer must see the evidence.")
    paired = {d.start() for _, d in pairs}
    for d in diseases:
        if d.start() in paired:
            continue
        if sells:
            add("stop", d.group(), "Naming a disease on a page that sells reads as a claim to treat it.")
        else:
            add("review", d.group(), "Page about a disease. It needs a named medical reviewer.")
    for m in _all(DRUGS, body):
        if sells:
            add("stop", m.group(), "Compares a supplement with a medicine, which implies it works like one.")
        else:
            add("review", m.group(), "Mentions a medicine. The medical reviewer must see it.")
    for m in _all(ABSOLUTE, body):
        add("review", m.group(), "An absolute promise. Show the proof or take it out.")
    if sells:
        for m in _all(FUNCTION, body):
            add("review", m.group(), "Describes an effect on the body. Allowed with proof and the standard disclaimer.")
    level = "stop" if any(f["level"] == "stop" for f in found) else "review" if found else "clear"
    return {"level": level, "findings": sorted(found, key=lambda f: f["level"] != "stop")}

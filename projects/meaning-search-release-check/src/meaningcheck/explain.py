"""One sentence on why a product came up, from the exact split of the gap."""

from .judge import GAINS
from .text import words


def pair(old, new, labels):
    """(a, b): a now stands above b though it did not today, choosing the costliest such swap."""
    def before(p):
        return old.index(p) if p in old else 99

    def gain(p):
        return GAINS.get(labels.get(p), 0.5)

    found = []
    for i, a in enumerate(new):
        for j, b in enumerate(old):
            now_b = new.index(b) if b in new else 99
            if b != a and now_b > i and before(a) > j:
                found.append((gain(b) - gain(a), -j, -i, a, b))
    return max(found)[3:] if found else None


def label_of(part, names, a):
    side = "keyword match" if part["list"] == "keyword" else "meaning search"
    if part["note"] == "missing":
        gone = " and ".join(names[p] for p in part["missing"])
        return f"{gone}: not in the {side} list, which gives it nothing"
    if part["note"] == "floor":
        return f"{side}: one of the two is last in that list (floor value)"
    return f"{side} on the word “{part['word']}”"


def why_text(parts, names, a, b, weight, gap):
    """Which of the two lists decides, and the largest part on that side."""
    if abs(gap) < 5e-7:
        return "The two have the same new score, so the catalogue order decides between them."
    side = {name: sum(p["value"] for p in parts if p["list"] == name) for name in ("keyword", "meaning")}
    lead = max(side, key=side.get)
    top = max((p for p in parts if p["list"] == lead), key=lambda p: p["value"])
    if top["note"] not in ("missing", "floor"):
        largest = f"mostly on the word “{top['word']}” (+{top['value']:.3f})"
    else:
        largest = f"mostly this: {label_of(top, names, a)} (+{top['value']:.3f})"
    meaning, keyword = side["meaning"], side["keyword"]
    if not weight:
        return f"Only the typed words count here, {largest}."
    if keyword < -0.0005 and meaning > 0:
        return (f"The typed words alone favour {names[b]}, by {-keyword:.3f} of the new score. "
                f"Meaning search favours {names[a]} by more, {meaning:.3f}, {largest}.")
    if meaning < -0.0005 and keyword > 0:
        return (f"Meaning search favours {names[b]}, by {-meaning:.3f} of the new score. "
                f"The typed words favour {names[a]} by more, {keyword:.3f}, {largest}.")
    return (f"The typed words give it {keyword:+.3f} of the lead and meaning search {meaning:+.3f}, "
            f"{largest}.")


def explain(shop, r, a, b):
    names = {p: shop.products[p]["name"] for p in (a, b)}
    parts = shop.split(r, a, b)
    gap = r["scores"].get(a, 0.0) - r["scores"].get(b, 0.0)
    rows = sorted(({"label": label_of(p, names, a), "list": p["list"], "value": p["value"]} for p in parts),
                  key=lambda x: -x["value"])
    sentence = f"{names[a]} now stands above {names[b]}. "
    sentence += why_text(parts, names, a, b, r["weight"], gap)
    own = set(words(f"{names[a]} {shop.products[a]['text']}"))
    unsaid = [w for w in dict.fromkeys(words(r["query"])) if w not in own
              and r["parts"]["meaning"].get(a, {}).get(w, 0) > 0]
    if unsaid and r["weight"]:
        listed = " or ".join(f"“{w}”" for w in unsaid)
        sentence += f" Its text never says {listed}, yet meaning search still gives it credit for that word."
    return {"sentence": sentence, "parts": rows, "gap": gap}

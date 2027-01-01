"""The client note. The sentences are recorded drafts; figures come from the sorting, and each sentence is checked."""
import json
import re
from pathlib import Path

DRAFTS = Path(__file__).parent / "drafts"
SOURCE = ("These sentences are recorded drafts, written by a Claude model while this demo was built, one set for "
          "each choice. No model runs now. Code puts in every figure and checks each sentence.")
NAMES = {"tiktok": "TikTok", "instagram": "Instagram", "facebook": "Facebook", "linkedin": "LinkedIn"}
SLOT = re.compile(r"\{(\w+)\.(\w+)\}")
FIGURES = {"shown": "total views", "bought": "views from the ad", "earned": "views without an ad",
           "times": "times the normal"}
PRAISE = re.compile(r"\b(hits?|viral|loved?|best|winners?|winning|top performer|success\w*|smashed|crushed)\b", re.IGNORECASE)
DENIED = re.compile(r"\b(not|no) (a |an )?(real )?(hit|winner|success)\b", re.IGNORECASE)
ADS_SAID = re.compile(r"\b(ads?|organic\w*|paid|bought)\b", re.IGNORECASE)
REASONS = re.compile(r"\b(because|thanks to|due to|drove|driven by|resonat\w*|caused|the reason|which is why)\b", re.IGNORECASE)


class Closed(ValueError):
    pass


def value(post, key):
    if key == "title":
        return f"“{post['title']}”"
    if key == "network":
        return NAMES[post["network"]]
    if key == "earned":
        low, high = post["earned_low"], post["earned_high"]
        if low is None:
            return None
        return f"{low:,}" if low == high else f"between {low:,} and {high:,}"
    if key == "times":
        return None if post["times"] is None else f"{post['times']:.1f}"
    # The total a network shows; where it states none and no ad ran, the count without ads is the whole count.
    number = post.get(key)
    if key == "shown" and number is None and post["bought"] == 0:
        number = post["organic"]
    return None if number is None else f"{number:,}"


def check(text, posts):
    """Why a draft sentence may not be sent, in plain words, or None."""
    slots = SLOT.findall(text)
    for key, name in slots:
        if key not in posts or name not in {*FIGURES, "title", "network"}:
            return "It names a figure that there is no such result for."
        if value(posts[key], name) is None:
            return "It asks for a figure that the files do not hold."
    plain = SLOT.sub(" ", text)
    if re.search(r"\d", plain):
        return "A figure was typed into the sentence instead of being taken from the results."
    named = {key for key, _ in slots} | {k for k, p in posts.items() if p["title"].lower() in plain.lower()}
    if PRAISE.search(DENIED.sub(" ", plain)):
        if not named:
            return "It praises a result but names no post, so nothing can be checked."
        for key in sorted(named):
            if posts[key]["group"] != "hit":
                return (f"It praises “{posts[key]['title']}”, which is not in the group “real hit” under the "
                        "rule you chose. The number can be right and the sentence still wrong.")
    if any(name == "shown" for _, name in slots) and not ADS_SAID.search(plain):
        return "It gives a total without saying whether ads are in it."
    # "We cannot judge it, because ..." explains the sorting, not a post's success.
    unjudged = named and all(posts[k]["group"] == "cannot" for k in named)
    if REASONS.search(plain) and not unjudged:
        return "It gives a reason why a post did well as a fact. The files cannot show a reason."
    return None


def render(text, posts):
    """The sentence as pieces of plain text and figures, each figure with the post it came from."""
    parts, end = [], 0
    for match in SLOT.finditer(text):
        parts.append({"text": text[end:match.start()]})
        key, name = match.groups()
        piece = {"text": value(posts[key], name)}
        if name in FIGURES:
            piece |= {"post": key, "figure": FIGURES[name]}
        parts.append(piece)
        end = match.end()
    parts.append({"text": text[end:]})
    return [p for p in parts if p["text"]]


def plain(parts):
    return "".join(p["text"] for p in parts)


def build(sorted_posts, choice):
    posts = {p["id"]: p for p in sorted_posts}
    out = []
    for s in json.loads((DRAFTS / f"{choice}.json").read_text())["sentences"]:
        struck = check(s["text"], posts)
        parts = render(s["text"], posts)
        item = {"id": s["id"], "parts": parts, "text": plain(parts), "struck": struck, "fix": None,
                "fix_template": s.get("fix")}
        # A correction is offered only if it passes the same check.
        if struck and s.get("fix") and check(s["fix"], posts) is None:
            item["fix"] = render(s["fix"], posts)
        out.append(item)
    return out


def release(sentences, name, accepted):
    name = name.strip()
    if not 1 <= len(name) <= 60:
        raise Closed("Type your name, 1 to 60 characters.")
    lines = []
    for s in sentences:
        if s["struck"]:
            if s["id"] not in accepted or not s["fix"]:
                raise Closed("A struck sentence is still unresolved. Accept its correction first.")
            lines.append(plain(s["fix"]))
        else:
            lines.append(s["text"])
    return " ".join(lines) + f"\n\nReleased by {name}. Nothing was sent anywhere: copy the note from here."

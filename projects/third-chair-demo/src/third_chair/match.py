from __future__ import annotations

import re

CPM_USD = 6.50
LICENCE_RATE = 0.12
AD_THRESHOLD = 0.5
MATCH_THRESHOLD = 0.7
_NOISE = re.compile(r"\((sped up|slowed|feat\.[^)]*)\)|- slowed|- sped up")
_BRAND_HANDLE = re.compile(r"_(shop|official|goods|studio|co)$")
_AD_TAGS = re.compile(r"#ad\b|#sponsored\b|use code", re.I)


def norm_title(s: str) -> str:
    s = _NOISE.sub(" ", s.lower())
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


class Catalogue:
    def __init__(self, tracks: list[dict]):
        self.tracks = {t["track_id"]: t for t in tracks}
        self.index = {norm_title(t["title"]): t["track_id"] for t in tracks}

    def match(self, audio_title: str, text: str) -> tuple[str | None, float, str]:
        n = norm_title(audio_title)
        if n in self.index:
            exact = audio_title.strip() == self.tracks[self.index[n]]["title"]
            return self.index[n], 0.97 if exact else 0.88, "exact title" if exact else "title after removing edit tags"
        toks = set(n.split())
        best: tuple[float, str] = (0.0, "")
        for title, tid in self.index.items():
            tt = set(title.split())
            j = len(toks & tt) / len(toks | tt) if toks | tt else 0.0
            if j > best[0]:
                best = (j, tid)
        if best[0] >= 0.67:
            return best[1], round(best[0] * 0.9, 2), "fuzzy title overlap"
        low = text.lower()
        for title, tid in self.index.items():
            if title in norm_title(low):
                return tid, 0.8, "title named in caption"
        return None, 0.0, "no catalogue audio"


def classify(source: str, p: dict) -> tuple[str, float, list[dict]]:
    sig = []

    def add(name: str, w: float):
        sig.append({"signal": name, "weight": w})

    if source == "adshelf":
        add("listed in ad library", 0.7)
    if p["paid"]:
        add("paid-partnership flag", 0.5)
    if _AD_TAGS.search(p["text"]):
        add("#ad / #sponsored / promo-code text", 0.3)
    if p["cta"] and "linktr" not in p["cta"]:
        add("shop call-to-action link", 0.25)
    if _BRAND_HANDLE.search(p["account"]):
        add("brand-style account handle", 0.2)
    score = round(min(1.0, sum(s["weight"] for s in sig)), 2)
    return ("ad" if score >= AD_THRESHOLD else "ugc"), score, sig


def narrate(p: dict, track: dict | None, how: str, mconf: float, kind: str, kconf: float, sig: list[dict],
            unlicensed: bool, spend: float) -> str:
    parts = []
    if track:
        parts.append(f"Audio matches '{track['title']}' by {track['artist']} ({how}, {mconf:.2f}).")
    else:
        parts.append("No catalogue track in the audio.")
    why = ", ".join(f"{s['signal']} (+{s['weight']:.2f})" for s in sig) or "no advertising signals"
    parts.append(f"Classified as {'an advertisement' if kind == 'ad' else 'user content'} at {kconf:.2f}: {why}.")
    if track and kind == "ad":
        parts.append("Advertiser holds no licence for this track." if unlicensed else "Advertiser is licensed for this track.")
        parts.append(f"Estimated spend ${spend:,.2f}.")
    return " ".join(parts)
